# LoomGrid UI 重构 · 批 2：Pro 主窗口重构（完整代码）

你是 LoomGrid Pro（PySide6 6.11 + QML / Qt Quick Controls **Basic**，深/浅双主题）的资深工程师。
第一批设计系统已落地：`lgui/theme.py` 现在是 **LoomGrid Fluent Workspace 1.0** 的新 token
（浅色为基准，系统蓝强调，`theme` context property 直读），`pro/qml/LgBtn.qml` 已按 Fluent 重写。
现在由你**重写 Pro 主窗口的三个 QML 文件**（完整文件，不是 diff），落实设计规范里的「Pro 第一屏」。

## 设计规范（必读，照此实现）


## B4. Pro 第一屏

### 设计裁定：恢复 Fusion 的纵向结构，并以现代文件队列表格升级

Pro 不需要左右两个巨大卡片。

主窗口从上到下只有五个核心区域：

```text
Windows 原生标题栏
菜单栏
文件命令工具条
文件工作区
任务操作栏
可折叠处理日志
状态栏
```

### 浅色主窗口示意

基准客户区：**1120 × 760**

```text
┌────────────────────────────────────────────────────────────────────┐
│ LoomGrid Pro — 负荷曲线批量生成                           ─  □  ×  │
├────────────────────────────────────────────────────────────────────┤
│ 文件(F)    视图(V)    工具(T)    帮助(H)                            │
├────────────────────────────────────────────────────────────────────┤
│ ＋ 添加文件...    移除选中    清空列表    │    打开输出目录          │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│  输入文件  0                                                       │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │ 文件名                  所在位置            大小        状态  │  │
│  ├──────────────────────────────────────────────────────────────┤  │
│  │                                                              │  │
│  │                                                              │  │
│  │                        [文件图标]                            │  │
│  │                  添加负荷数据文件                            │  │
│  │           将 Excel、CSV 文件或文件夹拖到这里                │  │
│  │                                                              │  │
│  │                  支持 XLSX、XLS、CSV 等                     │  │
│  │                                                              │  │
│  │                                                              │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  □ 快速模式  跳过预览，仍需确认生成               [ 开始处理 ]    │
├────────────────────────────────────────────────────────────────────┤
│  ▸ 处理日志                                           0 条错误     │
├────────────────────────────────────────────────────────────────────┤
│  就绪                                      0 个文件  ·  已选 0 个  │
└────────────────────────────────────────────────────────────────────┘
```

第一屏只需要让用户理解三件事：

1. 把文件拖进来，或点添加文件。
2. 需要时开启快速模式。
3. 点击开始处理。

没有品牌大标题、欢迎横幅、时段策略、独立主题按钮、半屏空日志。

---


---

## B6. 菜单栏、工具条、标题栏职责

| 区域 | 职责 | 不应该出现的内容 |
|---|---|---|
| Windows 标题栏 | 软件名、当前项目名、窗口操作 | 独立业务按钮、品牌宣传语 |
| 菜单栏 | 全量功能地图、低频功能、设置 | 任务进度、大量即时状态 |
| 命令工具条 | 高频、可立即执行的操作 | 复杂参数、低频维护功能 |
| 工作区 | 文件、图表、表格、结果 | 品牌装饰、宣传文案 |
| 底部操作栏 | 推进当前流程 | 全局设置 |
| 状态栏 | 简短状态、数量、必要快捷键 | 内部开发版本信息、长教程 |

### Pro 菜单结构

```text
文件(F)
  添加文件...                    Ctrl+O
  添加文件夹...
  移除选中                       Del
  清空列表
  ─────────────────
  打开输出目录
  ─────────────────
  退出                           Alt+F4

视图(V)
  处理日志                       Ctrl+L
  ─────────────────
  主题 >
      跟随系统
      浅色
      深色
  界面密度 >
      标准
      紧凑
  重置窗口布局

工具(T)
  充放时段策略管理...
  其他原有工具项...

帮助(H)
  使用手册                       F1
  快捷键说明
  关于 LoomGrid Pro
```

### Pro Max 菜单结构

```text
文件(F)
  添加文件...
  添加文件夹...
  移除选中
  清空列表
  ─────────────────
  打开项目...
  保存项目
  原有项目命令...
  ─────────────────
  设置输出目录...
  打开输出目录
  退出

视图(V)
  处理日志
  主题 >
  界面密度 >
  重置窗口布局

工具(T)
  负荷模拟...
  健康评分...
  充放时段策略管理...
  ─────────────────
  设置...

储能分析(A)
  专业分析...
  分析引擎 >
  其他原有储能功能...

帮助(H)
  快速入门
  使用手册
  快捷键说明
  关于 LoomGrid Pro Max
```

已有快捷键在统一前应建立兼容清单，尤其是当前 Pro Max 图 13 中工具按钮写着 `Ctrl+Enter`、状态栏却写着 `Ctrl+R` 的冲突。建议统一主快捷键为 `Ctrl+Enter`，旧快捷键若已被用户使用，则保留兼容别名。

---


---

## B7. 正式裁定：「时段策略」到底放在哪里

这是这次重构最不能含糊的一条。

### 裁定一：Pro 启动主窗不显示「时段策略」

以下位置全部禁止常驻：

- 产品标题栏。
- 品牌区。
- 文件命令工具条。
- 空态引导。
- 文件列表。
- 主操作栏。
- 状态栏。

它不是物料导入操作，也不是每次生成负荷曲线的必备操作。

### 裁定二：全局策略维护放在工具菜单

```text
工具 → 充放时段策略管理...
```

这恢复 Fusion 的正确入口层级，同时使其比原先更容易理解和发现。

### 裁定三：实际使用策略的地方提供上下文入口

| 业务场景 | 是否出现 |
|---|---|
| 尚未导入文件 | 不出现 |
| 添加负荷文件 | 不出现 |
| 字段映射 | 不出现 |
| 普通负荷曲线预览 | 默认不出现 |
| 启用依赖时段的图表设置 | 出现策略选择 |
| Pro Max 的策略设置页 | 出现 |
| 专业分析中的充放电空间计算 | 出现 |
| 依赖策略的计算缺少配置 | 显示针对性提示 |
| 软件全局维护 | 工具菜单 |

在专业分析中应当这样设计：

```text
充放时段

地区          [ 浙江省               ▾ ]
适用策略      [ 2026 年夏季策略       ▾ ]

              管理时段策略...
```

缺少配置时：

```text
ⓘ 当前月份未配置充放时段，无法计算对应的充放电空间。

  选择策略...    管理时段策略...
```

不是在启动主窗口上预先放一个大按钮，让用户自己猜它什么时候有用。

### 裁定四：区分「选择策略」与「管理策略」

二者不是一回事。

- 选择策略：给当前项目、资产、月份指定适用规则。
- 管理策略：维护地区、月份、时段、导入导出等全局策略数据。

普通分析用户不应该为了选择一个已有策略，被迫进入管理器。

---


---

## C1. 图 4：Pro 主窗口 · 空态

### ① 当前问题

1. 文件输入只占左侧约三分之一，大部分面积给了没有内容的状态和日志。
2. 顶部品牌条、时段策略、切换主题占据首屏最重要的位置。
3. 三个大圆角容器的层级相似，用户难以判断工作中心。

### ② 新布局

采用 B4 的纵向工作区。

自上而下：

| 区域 | 高度 |
|---|---:|
| 菜单栏 | 30 |
| 命令工具条 | 44 |
| 文件工作区 | 自适应填满 |
| 任务操作栏 | 56 |
| 日志折叠栏 | 36 |
| 状态栏 | 26 |

文件区左、右边距 16，顶部 12。

在 1120×760 的客户区内，文件区可获得约 568 px 的纵向空间，不再被大片日志挤压。

### ③ 关键视觉

- 整体背景：`bg`。
- 工作区：`surface`。
- 表头：`surfaceSubtle`。
- 输入文件标题：15 px，600。
- 文件数量：13 px，`textSecondary`。
- 空态图标：44 px，`textTertiary`。
- 空态主要文字：18 px，600。
- 描述：14 px。
- 文件类型说明：12 px。
- 工具条「添加文件」使用蓝色线性加号，普通文字。
- 「开始处理」主按钮宽 116，高 36，空态禁用。

拖入有效文件时，整个文件区使用 2 px `accent` 轮廓及 `selection` 轻背景。

非拖入状态不显示永久虚线框。

### ④ 状态设计

| 状态 | 界面 |
|---|---|
| 空态 | 显示文件图标和拖入说明 |
| 加载 | 文件区显示「正在读取文件信息…」，可取消读取 |
| 已添加 | 空态替换为表格，主操作启用 |
| 错误 | 顶部嵌入提示条，列出无法读取的文件及原因 |

### ⑤ 文案

```text
添加负荷数据文件

将 Excel、CSV 文件或文件夹拖到这里，
或点击工具栏中的「添加文件」。

支持 XLSX、XLS、XLSM、XLSB、CSV
```

快速模式：

```text
□ 快速模式    跳过预览，仍需确认生成
```

底部：

```text
就绪                                  0 个文件 · 已选 0 个
```

删除：

```text
refactor of Fusion v2.3.40
v0.3 Beta · ADR-0001
```

开发信息统一放入「关于」中的技术信息区域。

---


---

## C2. 图 5：Pro 主窗口 · 已载入文件

### ① 当前问题

依据现有主窗结构和前身对照：

1. 左侧窄列表不利于显示长文件名、文件路径与状态。
2. 即使只有一个文件，大面积空日志也无法提供有效信息。
3. 当前布局不利于批量文件的检查和异常定位。

### ② 新布局

文件区直接转为完整数据队列：

```text
 输入文件  12                                         已选 2 个

 ┌─────────────────────────────────────────────────────────────────┐
 │    文件名                        所在位置         大小    状态   │
 ├─────────────────────────────────────────────────────────────────┤
 │    一期车间_202607.xlsx          D:\客户\一期     2.4 MB  待处理 │
 │    二期车间_202607.xlsx          D:\客户\二期     1.8 MB  待处理 │
 │    办公楼_202607.csv             D:\客户\办公楼   846 KB  待处理 │
 │    综合厂房.xlsx                 D:\客户\厂房       —    读取失败│
 │                                                                 │
 └─────────────────────────────────────────────────────────────────┘

 □ 快速模式  跳过预览，仍需确认生成                   [ 开始处理 ]
```

表格使用 Windows 文件管理器式行选择，不需要为每一行再放一个巨大复选框。

### ③ 关键尺寸

| 列 | 推荐宽度 |
|---|---:|
| 文件图标 | 32 |
| 文件名 | 剩余空间的约 50%，最小 200 |
| 所在位置 | 剩余空间，最小 160 |
| 大小 | 100 |
| 状态 | 124 |

- 表头 32，数据行 32。
- 支持拖动列宽。
- 窄窗口首先隐藏所在位置列，完整路径通过 Tooltip 和详情查看。
- 相同文件名必须能通过路径区分。
- 默认不额外占用一整行重复显示总大小，放入状态栏。

### ④ 状态设计

#### 待处理

```text
共 12 个文件 · 24.6 MB · 已选 2 个
```

#### 正在生成

底部操作区调整为：

```text
正在生成  7/12    一期车间_202607.xlsx                  58%  [取消处理]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

进度条高 4–6。

日志根据用户上次设置展开；首次运行可自动展开至 160–200 高。

#### 完成

```text
✓ 已生成 36 张图表，耗时 18 秒。         查看结果    [打开输出目录]
```

文件列表保留，允许继续处理。

#### 部分失败

```text
⚠ 已完成 10 个文件，2 个文件处理失败。

查看失败文件    复制错误信息    重新处理失败项
```

重新处理失败项若后台尚不支持单独重试，可先用「选中失败项」衔接现有处理流程，不把未实现能力伪装成可用。

### ⑤ 快捷键与文案

| 操作 | 快捷键 |
|---|---|
| 添加文件 | Ctrl+O |
| 全选 | Ctrl+A |
| 移除选中 | Del |
| 开始处理 | Ctrl+Enter |
| 展开处理日志 | Ctrl+L |
| 取消运行任务 | Esc，按当前上下文确认 |

「取消处理」只在有任务可取消时出现。

不再在空闲状态长期展示一个禁用的取消按钮。

---


---

## 已落地的 theme token（`theme.<名字>`，QML 里直接用）

- 颜色：`bg` `surface` `surfaceRaised` `surfaceSubtle` `surfaceInput` `surfaceHover` `surfacePressed`
  `border` `borderSubtle` `borderStrong` `textPrimary` `textSecondary` `textTertiary` `textDisabled`
  `accent` `accentHover` `accentPressed` `onAccent` `selection` `selectionHover` `selectionInactive`
  `focus` `disabledBg` `danger` `dangerBg` `dangerFill` `onDanger` `warn` `warnBg` `ok` `okBg` `info` `infoBg`
  `transparent`
- 字阶：`fDisplay 26` `fPageTitle 20` `fDialogTitle 18` `fSectionTitle 15` `fBody 14` `fBodyStrong 14`
  `fControl 13` `fTable 13` `fTableHeader 13` `fCaption 12` `fMetric 22` `fMono 13` `fStatus 12`
- 间距 `sp1 4` `sp2 8` `sp3 12` `sp4 16` `sp5 24` `sp6 32` `sp7 48`
- 圆角 `radiusWork 0` `radiusCtl 2` `radiusMenu 3` `radiusPanel 4`
- 度量：`controlHeight 32` `primaryHeight 36` `rowHeight 32` `toolbarHeight 44` `menuBarHeight 30`
  `statusBarHeight 26` `tabHeight 38` `inputHeight 32` `compact`
- 旧名兼容仍在（`bgBase` `bgPanel` `bgRaised` `lineSubtle` `lineStrong` `accentGlow` `accentInk` `success` `warning` `fs1..fs8` `sp1..sp7` `rad1..rad4` `dur1..dur4` `ctlXs/ctlSm2/ctlSm/ctlMd/ctlLg/ctlMin`）。
- `pro/qml/LgBtn.qml`（新）：`variant` ∈ primary / secondary / ghost / danger；`size` ∈ sm / md / lg；
  自带 Fluent 高度/颜色/hover/focus 环。主按钮 36 高，普通 32，small 28。

## 现有源码（要被你重写的 6 个文件全文）



### pro/qml/Main.qml（427 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "strategy"

ApplicationWindow {
    id: win
    width: 1120
    height: 760
    minimumWidth: 960
    minimumHeight: 560
    visible: true
    title: "LoomGrid Pro"
    color: theme.bgBase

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

    property string logBuffer: ""
    // compact 断点：窄窗自动收起日志面板（可手动展开）
    property bool logExpanded: true
    onWidthChanged: if (width < 1000) logExpanded = false

    // 子组件属性与 context property 同名（tools）时，`tools: tools` 会自引用成 undefined
    // （Qt 6 绑定作用域先看对象自身属性）。由根窗口接住 context property，再显式传下去。
    readonly property var toolsBridge: tools

    menuBar: MainMenuBar {
        tools: win.toolsBridge
        editable: !app.busy && !app.input.scanning
        hasFiles: app.files.length > 0
        canStart: !app.busy && !app.input.scanning && app.files.length > 0
        darkMode: app.themeName === "deep"
        onAddRequested: fileDialog.open()
        onClearRequested: filePanel.requestClear()
        onStartRequested: app.start()
        onToggleThemeRequested: app.toggleTheme()
        onExitRequested: win.close()
    }

    MainLogModel { id: logModel }

    MainNoticeQueue {
        id: notices
        tools: win.toolsBridge
    }

    Connections {
        target: notices
        function onLogRequested(message) { logModel.appendMessage(message) }
        function onStatusRequested(message) { win.logBuffer += message + "\n" }
        function onDisplayRequested() { noticeDialog.open() }
        function onCurrentChanged() {
            if (notices.current === null)
                noticeDialog.close()
        }
        function onCloseRequested() { win.close() }
    }

    Dialog {
        id: noticeDialog

        property var item: notices.current

        modal: true
        anchors.centerIn: parent
        width: Math.min(560, win.width - 48)
        closePolicy: Popup.NoAutoClose
        title: item ? (item.title || "提示") : "提示"
        padding: 20

        background: Rectangle {
            color: theme.bgPanel
            radius: 12
            border.width: 1
            border.color: theme.lineSubtle
        }

        contentItem: ColumnLayout {
            spacing: 12

            ScrollView {
                Layout.fillWidth: true
                Layout.maximumHeight: 320
                clip: true

                TextArea {
                    text: noticeDialog.item ? (noticeDialog.item.message || "") : ""
                    color: theme.textPrimary
                    readOnly: true
                    selectByMouse: true
                    wrapMode: TextEdit.Wrap
                    background: null
                }
            }

            Flow {
                Layout.fillWidth: true
                spacing: 8

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "generation"
                    text: "打开输出目录"
                    onClicked: notices.resolve("openDirectory")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "generation"
                    text: "复制路径"
                    variant: "secondary"
                    onClicked: notices.resolve("copyDirectory")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "generation"
                             && !!noticeDialog.item.report
                    text: "打开报告"
                    variant: "secondary"
                    onClicked: notices.resolve("openReport")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "generation"
                             && app.canRetryFailed
                    text: "重试失败项"
                    variant: "secondary"
                    onClicked: {
                        notices.resolve("close")
                        app.retryFailed()
                    }
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "generation"
                             && !!noticeDialog.item.canReturn
                    text: "返回预览"
                    variant: "secondary"
                    onClicked: notices.resolve("returnPreview")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "question"
                    text: "确认"
                    onClicked: notices.resolve("yes")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "question"
                    text: "取消"
                    variant: "secondary"
                    onClicked: notices.resolve("no")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind !== "question"
                    text: "关闭"
                    onClicked: notices.resolve("close")
                }
            }
        }
    }

    Component.onCompleted: app.enableUiDialogs()

    // LgBtn 已提到 pro/qml/LgBtn.qml（Main / PreviewDialog / ExportConfirmDialog 共用）

    StrategyManager {
        id: strategyManager
        transientParent: win
    }

    Connections {
        target: app.strategy

        function onStrategySelected(province) {
            win.logBuffer += "已选择时段策略：" + province + "\n"
        }

        function onStrategySaved(province) {
            win.logBuffer += "已保存时段策略：" + province + "\n"
        }
    }

    FileDialog {
        id: fileDialog
        title: "选择负荷数据文件"
        fileMode: FileDialog.OpenFiles
        nameFilters: ["Excel / CSV (*.xlsx *.xls *.csv)", "所有文件 (*)"]
        onAccepted: app.addFiles(selectedFiles)
    }

    Connections {
        target: app
        function onLogLine(line) { win.logBuffer += line + "\n"; logModel.appendMessage(line) }
        function onDialogRequested(token, kind, payload) {
            if (kind === "preview") {
                if (payload && payload.resume_preview === true) {
                    // 从导出确认「返回预览窗口」：复用上次会话，新 token 重绑
                    if (app.preview.resumeFor(token, (payload.highlight_flags || {}))) {
                        previewDlg.closingInternally = false
                        previewDlg.show()
                        previewDlg.raise()
                        previewDlg.requestActivate()
                    } else {
                        app.cancelDialog(token)
                    }
                } else {
                    previewDlg.openFor(token, payload)
                }
            }
            else if (kind === "export_confirm") exportDlg.openFor(token, payload)
            else if (kind === "mapping") mappingDlg.openFor(token, payload)
        }
    }

    header: Rectangle {
        height: 56
        color: theme.bgPanel

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            color: theme.lineSubtle
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 20
            anchors.rightMargin: 20
            spacing: 12

            Rectangle { width: 6; height: 22; radius: 3; color: theme.accent }
            Text { text: "LoomGrid"; color: theme.textPrimary; font.pixelSize: theme.fs5; font.bold: true }
            Text { text: "Pro"; color: theme.accent; font.pixelSize: theme.fs5; font.bold: true }
            Text { text: "负荷曲线批量生成 · refactor of Fusion v2.3.40"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
            Item { Layout.fillWidth: true }
            LgBtn {
                text: app.strategy.selected
                      ? "时段策略 · " + app.strategy.selected
                      : "时段策略"
                variant: "secondary"
                onClicked: strategyManager.openManager()
            }
            LgBtn { text: "打开输出"; variant: "ghost"; onClicked: tools.openOutput() }
            LgBtn { text: "切换主题"; variant: "ghost"; onClicked: app.toggleTheme() }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 16

        // 左：文件（FileListPanel：多选 / 右键菜单 / 全选 / Delete / 清空确认）
        // 2026-12-26 GPT：左欄 380 固定 → 窄窗时右欄被挤。改成随窗宽收（1120 时仍是 380，960 时 ≈326，地板 260）。
        FileListPanel {
            id: filePanel
            Layout.preferredWidth: Math.max(260, Math.min(380, win.width * 0.34))
            Layout.minimumWidth: 260
            Layout.fillHeight: true
            onAddRequested: fileDialog.open()
        }

        // 右：状态 + 日志
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 96
                color: theme.bgPanel
                radius: theme.rad2
                border.width: 1
                border.color: theme.lineSubtle

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 8

                    RowLayout {
                        spacing: 10
                        Text { text: "状态"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
                        Rectangle {
                            width: statusText.implicitWidth + 16
                            height: 22
                            radius: theme.rad1
                            color: theme.bgRaised
                            border.width: 1
                            border.color: app.busy ? theme.accent : theme.lineStrong
                            Text {
                                id: statusText
                                anchors.centerIn: parent
                                text: app.status
                                color: app.busy ? theme.accent : theme.textPrimary
                                font.pixelSize: theme.fs2
                            }
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: app.progressMax > 0 ? app.progress + " / " + app.progressMax : ""
                            color: theme.textTertiary
                            font.pixelSize: theme.fs2
                        }
                        // 2026-12-26 compact 断点：窄窗（<1000）自动收起日志，按钮可手动展开
                        LgBtn {
                            text: win.logExpanded ? "收起日志" : "展开日志"
                            variant: "secondary"
                            size: "sm"
                            onClicked: win.logExpanded = !win.logExpanded
                        }
                    }

                    ProgressBar {
                        Layout.fillWidth: true
                        from: 0
                        to: Math.max(1, app.progressMax)
                        value: app.progress
                        visible: app.progressMax > 0
                    }
                }
            }

            Rectangle {
                visible: win.logExpanded
                Layout.fillWidth: true
                Layout.fillHeight: win.logExpanded
                color: theme.bgPanel
                radius: theme.rad2
                border.width: 1
                border.color: theme.lineSubtle

                ListView {
                    id: logArea
                    anchors.fill: parent
                    anchors.margins: 12
                    clip: true
                    model: logModel
                    delegate: Text {
                        required property string line
                        text: line
                        color: theme.textSecondary
                        font.pixelSize: theme.fs2
                        width: logArea.width
                        wrapMode: Text.Wrap
                    }
                }
            }

            RowLayout {
                spacing: 10
                LgBtn {
                    text: "开始处理"
                    variant: "primary"
                    enabled: !app.busy && !app.input.scanning && app.files.length > 0
                    onClicked: app.start()
                }
                LgBtn {
                    text: "取消"
                    variant: "danger"
                    enabled: app.busy
                    onClicked: app.cancel()
                }
                CheckBox {
                    text: "快速模式（跳过预览设置，仍会显示导出确认）"
                    implicitHeight: theme.ctlSm
                    checked: tools.quickMode
                    onToggled: tools.setQuickMode(checked)
                }
                Item { Layout.fillWidth: true }
                Text { text: "v0.3 Beta · ADR-0001"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
            }
        }
    }

    PreviewDialog {
        id: previewDlg
        transientParent: win
    }

    ExportConfirmDialog {
        id: exportDlg
        objectName: "exportConfirmDlg"
        transientParent: win
        uiTheme: theme
        api: exportConfirm
        controller: app

        onCompleted: function(returnedToPreview) {
            if (!returnedToPreview)
                app.preview.releaseRetained()
        }
    }

    MappingDialog {
        id: mappingDlg
    }

    DropOverlay {
        id: windowDropOverlay
        anchors.fill: parent
        accepting: !app.busy && !app.input.scanning
    }

}

```


### pro/qml/MainMenuBar.qml（146 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs as NativeDialogs

MenuBar {
    id: root

    required property var tools

    required property bool editable
    required property bool hasFiles
    required property bool canStart
    required property bool darkMode

    signal addRequested()
    signal clearRequested()
    signal startRequested()
    signal toggleThemeRequested()
    signal exitRequested()

    Menu {
        title: "文件"

        Action {
            text: "添加表格文件..."
            shortcut: "Ctrl+O"
            enabled: root.editable

            onTriggered: root.addRequested()
        }

        Action {
            text: "清空文件列表"
            enabled: root.editable && root.hasFiles

            onTriggered: root.clearRequested()
        }

        MenuSeparator {}

        Action {
            text: "开始处理"
            enabled: root.canStart

            onTriggered: root.startRequested()
        }

        MenuSeparator {}

        Action {
            text: "打开输出文件夹"

            onTriggered: root.tools.openOutput()
        }

        MenuSeparator {}

        Action {
            text: "导入配置..."
            enabled: root.editable

            onTriggered: importDialog.open()
        }

        Action {
            text: "导出配置..."

            onTriggered: exportDialog.open()
        }

        MenuSeparator {}

        Action {
            text: "退出"
            shortcut: "Ctrl+Q"

            onTriggered: root.exitRequested()
        }
    }

    Menu {
        title: "视图"

        Action {
            text: "深色模式"
            shortcut: "Ctrl+T"

            checkable: true
            checked: root.darkMode

            onTriggered: root.toggleThemeRequested()
        }
    }

    Menu {
        title: "帮助"

        Action {
            text: "关于"

            onTriggered: root.tools.showAbout()
        }
    }

    Shortcut {
        sequence: "F5"
        context: Qt.ApplicationShortcut

        enabled: root.canStart

        onActivated: root.startRequested()
    }

    NativeDialogs.FileDialog {
        id: importDialog

        title: "导入配置"
        fileMode: NativeDialogs.FileDialog.OpenFile

        nameFilters: [
            "JSON配置文件 (*.json)"
        ]

        onAccepted: {
            root.tools.requestImportConfig(selectedFile)
        }
    }

    NativeDialogs.FileDialog {
        id: exportDialog

        title: "导出配置"
        fileMode: NativeDialogs.FileDialog.SaveFile

        defaultSuffix: "json"

        nameFilters: [
            "JSON配置文件 (*.json)"
        ]

        onAccepted: {
            root.tools.exportConfig(selectedFile)
        }
    }
}

```


### pro/qml/FileListPanel.qml（663 行）

```qml

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root

    property var api: app.input

    readonly property var rows: api.rows || []
    readonly property var stats: api.stats || ({})

    readonly property bool editable:
        !app.busy && !api.scanning

    property var selectedPaths: []

    property int anchorIndex: -1

    property string contextPath: ""

    signal addRequested()

    implicitWidth: 440
    implicitHeight: 290

    radius: theme.rad3
    color: theme.bgPanel

    border.width: 1
    border.color: theme.lineSubtle

    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.buttonText: theme.textPrimary

    function isSelected(path) {
        return selectedPaths.indexOf(path) >= 0
    }

    function clearSelection() {
        selectedPaths = []
        anchorIndex = -1
        filesView.currentIndex = -1
    }

    function selectAll() {
        var paths = []

        for (var i = 0; i < rows.length; ++i)
            paths.push(rows[i].path)

        selectedPaths = paths

        if (paths.length > 0) {
            anchorIndex = 0
            filesView.currentIndex = 0
        }
    }

    function selectIndex(index, modifiers) {
        if (index < 0 || index >= rows.length)
            return

        var path = rows[index].path

        var ctrl =
            (modifiers & Qt.ControlModifier) !== 0

        var shift =
            (modifiers & Qt.ShiftModifier) !== 0

        var next = ctrl ? selectedPaths.slice() : []

        if (shift && anchorIndex >= 0) {
            var first = Math.min(anchorIndex, index)
            var last = Math.max(anchorIndex, index)

            for (var i = first; i <= last; ++i) {
                var p = rows[i].path

                if (next.indexOf(p) < 0)
                    next.push(p)
            }
        } else if (ctrl) {
            var found = next.indexOf(path)

            if (found >= 0)
                next.splice(found, 1)
            else
                next.push(path)

            anchorIndex = index
        } else {
            next = [path]
            anchorIndex = index
        }

        selectedPaths = next

        filesView.currentIndex = index

        filesView.forceActiveFocus()

        filesView.positionViewAtIndex(
            index,
            ListView.Contain
        )
    }

    function removeSelection() {
        if (!editable || selectedPaths.length === 0)
            return

        var paths = selectedPaths.slice()

        clearSelection()

        api.removeFiles(paths)
    }

    function requestClear() {
        if (!editable || rows.length === 0)
            return

        confirmClear.open()
    }

    function openItemMenu(item, point, index) {
        contextPath = rows[index].path

        if (!isSelected(contextPath))
            selectIndex(index, Qt.NoModifier)

        var pos = item.mapToItem(
            root,
            point.x,
            point.y
        )

        itemMenu.popup(pos.x, pos.y)
    }

    Connections {
        target: root.api

        function onChanged() {
            var valid = []

            for (var i = 0; i < root.rows.length; ++i)
                valid.push(root.rows[i].path)

            var next = []

            for (var j = 0; j < root.selectedPaths.length; ++j) {
                if (valid.indexOf(root.selectedPaths[j]) >= 0)
                    next.push(root.selectedPaths[j])
            }

            root.selectedPaths = next

            if (root.anchorIndex >= root.rows.length)
                root.anchorIndex = -1
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12

        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: "输入文件"

                color: theme.textPrimary

                font.pixelSize: theme.fs3
                font.bold: true
            }

            Text {
                text: (root.stats.count || 0) + " 个"

                color: theme.textTertiary
                font.pixelSize: theme.fs2
            }

            Item {
                Layout.fillWidth: true
            }

            LgBtn {
                text: "添加文件"
                variant: "secondary"

                enabled: root.editable

                onClicked: root.addRequested()
            }

            LgBtn {
                text: "移除选中"
                variant: "ghost"

                enabled: root.editable
                         && root.selectedPaths.length > 0

                onClicked: root.removeSelection()
            }

            LgBtn {
                text: "清空"
                variant: "ghost"

                enabled: root.editable
                         && root.rows.length > 0

                onClicked: root.requestClear()
            }
        }

        Rectangle {
            id: listFrame

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 100

            radius: theme.rad2
            color: theme.bgRaised

            border.width: 1
            border.color: theme.lineSubtle

            // 空白区手势位于列表下方，不拦截列表行。
            MouseArea {
                anchors.fill: parent

                acceptedButtons: Qt.LeftButton | Qt.RightButton

                onClicked: function(mouse) {
                    if (mouse.button === Qt.LeftButton) {
                        root.clearSelection()
                    } else {
                        var pos = mapToItem(
                            root,
                            mouse.x,
                            mouse.y
                        )

                        emptyMenu.popup(pos.x, pos.y)
                    }
                }
            }

            ListView {
                id: filesView

                anchors.fill: parent
                anchors.margins: 6

                clip: true

                model: root.rows

                currentIndex: -1
                keyNavigationEnabled: false

                spacing: 3

                ScrollBar.vertical: ScrollBar {
                }

                Keys.onPressed: function(event) {
                    if (
                        event.key === Qt.Key_Delete
                        || event.key === Qt.Key_Backspace
                    ) {
                        root.removeSelection()
                        event.accepted = true
                        return
                    }

                    if (
                        event.key === Qt.Key_A
                        && (event.modifiers & Qt.ControlModifier)
                    ) {
                        root.selectAll()
                        event.accepted = true
                        return
                    }

                    if (event.key === Qt.Key_Escape) {
                        root.clearSelection()
                        event.accepted = true
                        return
                    }

                    if (
                        event.key === Qt.Key_Down
                        || event.key === Qt.Key_Up
                    ) {
                        var step =
                            event.key === Qt.Key_Down ? 1 : -1

                        var next = Math.max(
                            0,
                            Math.min(
                                count - 1,
                                currentIndex + step
                            )
                        )

                        root.selectIndex(
                            next,
                            event.modifiers
                        )

                        event.accepted = true
                    }
                }

                delegate: Rectangle {
                    id: fileDelegate

                    required property var modelData
                    required property int index

                    readonly property bool selected:
                        root.isSelected(modelData.path)

                    width: filesView.width
                    height: 48

                    radius: theme.rad2

                    color: selected
                           ? theme.bgPanel
                           : rowMouse.containsMouse
                             ? theme.bgPanel
                             : "transparent"

                    border.width: selected ? 1 : 0
                    border.color: theme.lineStrong

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 10
                        anchors.rightMargin: 14

                        spacing: 10

                        Text {
                            text: String(
                                fileDelegate.index + 1
                            )

                            Layout.preferredWidth: 30

                            color: theme.textTertiary
                            font.pixelSize: theme.fs2
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2

                            Text {
                                Layout.fillWidth: true

                                text: fileDelegate.modelData.name

                                color: theme.textPrimary

                                font.pixelSize: theme.fs3
                                font.bold: fileDelegate.selected

                                textFormat: Text.PlainText
                                elide: Text.ElideMiddle
                            }

                            Text {
                                Layout.fillWidth: true

                                text:
                                    fileDelegate.modelData.directory

                                color: theme.textTertiary
                                font.pixelSize: theme.fs2

                                textFormat: Text.PlainText
                                elide: Text.ElideMiddle
                            }
                        }

                        Text {
                            text: fileDelegate.modelData.size_text

                            color: theme.textSecondary
                            font.pixelSize: theme.fs2
                        }
                    }

                    MouseArea {
                        id: rowMouse

                        anchors.fill: parent

                        hoverEnabled: true

                        acceptedButtons:
                            Qt.LeftButton | Qt.RightButton

                        onClicked: function(mouse) {
                            if (mouse.button === Qt.RightButton) {
                                root.openItemMenu(
                                    fileDelegate,
                                    mouse,
                                    fileDelegate.index
                                )
                            } else {
                                root.selectIndex(
                                    fileDelegate.index,
                                    mouse.modifiers
                                )
                            }
                        }

                        onDoubleClicked: function(mouse) {
                            if (mouse.button === Qt.LeftButton) {
                                root.api.openLocation(
                                    fileDelegate.modelData.path
                                )
                            }
                        }
                    }

                    ToolTip.visible: rowMouse.containsMouse
                    ToolTip.delay: 700

                    ToolTip.text: fileDelegate.modelData.path
                }
            }

            // 空状态纯视觉，不定义 MouseArea 或 DropArea。
            Column {
                anchors.centerIn: parent

                visible: root.rows.length === 0
                         && !root.api.scanning

                spacing: 7

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter

                    text: "拖放 Excel / CSV 文件或文件夹到此处"

                    color: theme.textSecondary
                    font.pixelSize: theme.fs3
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter

                    text: "或点击「添加文件」按钮"

                    color: theme.textTertiary
                    font.pixelSize: theme.fs2
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter

                    text: "支持 XLSX、XLS、CSV、XLSM、XLSB"

                    color: theme.textTertiary
                    font.pixelSize: theme.fs2
                }
            }

            Column {
                anchors.centerIn: parent

                visible: !!root.api.scanning

                spacing: 6

                BusyIndicator {
                    anchors.horizontalCenter: parent.horizontalCenter

                    running: parent.visible
                }

                Text {
                    text: "正在扫描文件夹…"

                    color: theme.textSecondary
                    font.pixelSize: theme.fs2
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Text {
                text:
                    "共 " + (root.stats.count || 0) + " 个文件"
                    + "  ·  "
                    + (root.stats.size_text || "0.0 KB")
                    + (
                        root.stats.unknown
                        ? "  ·  "
                          + root.stats.unknown
                          + " 个大小未知"
                        : ""
                    )

                color: theme.textTertiary
                font.pixelSize: theme.fs2

                Layout.fillWidth: true

                elide: Text.ElideRight
            }

            Text {
                text: "已选 " + root.selectedPaths.length + " 个"

                color: theme.textSecondary
                font.pixelSize: theme.fs2
            }
        }
    }

    Menu {
        id: itemMenu

        parent: root

        MenuItem {
            text: "打开文件所在位置"

            onTriggered: root.api.openLocation(
                root.contextPath
            )
        }

        MenuItem {
            text: root.selectedPaths.length > 1
                  ? "移除选中的 "
                    + root.selectedPaths.length
                    + " 个文件"
                  : "从列表中移除"

            enabled: root.editable

            onTriggered: root.removeSelection()
        }
    }

    Menu {
        id: emptyMenu

        parent: root

        MenuItem {
            text: "清空列表"

            enabled: root.editable
                     && root.rows.length > 0

            onTriggered: root.requestClear()
        }
    }

    Dialog {
        id: confirmClear

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true

        closePolicy: Popup.CloseOnEscape

        width: Math.min(
            380,
            parent.width - 40
        )

        padding: 18

        background: Rectangle {
            radius: theme.rad3
            color: theme.bgPanel

            border.width: 1
            border.color: theme.lineStrong
        }

        contentItem: ColumnLayout {
            spacing: 16

            Text {
                text: "确认清空"

                color: theme.textPrimary

                font.pixelSize: theme.fs4
                font.bold: true
            }

            Text {
                text:
                    "清空全部 "
                    + root.rows.length
                    + " 个文件？"

                color: theme.textSecondary
                font.pixelSize: theme.fs3
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"
                    variant: "secondary"

                    onClicked: confirmClear.close()
                }

                LgBtn {
                    text: "清空"
                    variant: "danger"

                    enabled: root.editable

                    onClicked: {
                        root.clearSelection()
                        root.api.clearFiles()

                        confirmClear.close()
                    }
                }
            }
        }
    }
}

```


### pro/qml/MainLogModel.qml（41 行）

```qml
import QtQuick

ListModel {
    id: root

    property int maximumBlockCount: 2000

    signal appended()

    function appendMessage(message) {
        const timestamp = Qt.formatTime(
            new Date(),
            "HH:mm:ss"
        )

        appendTimestampedMessage(
            "[" + timestamp + "] " + String(message)
        )
    }

    function appendTimestampedMessage(message) {
        const lines = String(message)
            .replace(/\r\n/g, "\n")
            .replace(/\r/g, "\n")
            .split("\n")

        for (let index = 0; index < lines.length; ++index) {
            append({
                line: lines[index]
            })
        }

        const excess = count - maximumBlockCount

        if (excess > 0)
            remove(0, excess)

        appended()
    }
}

```


### pro/qml/MainNoticeQueue.qml（175 行）

```qml
import QtQuick

QtObject {
    id: root

    required property var tools

    property var pending: []
    property var current: null

    readonly property bool active: current !== null

    signal displayRequested()
    signal returnPreviewRequested()
    signal closeRequested()
    signal logRequested(string message)
    signal statusRequested(string message)

    function enqueue(item) {
        let next = pending.slice()
        next.push(item)

        pending = next

        if (current === null)
            advance()
    }

    function advance() {
        if (current !== null || pending.length === 0)
            return

        let next = pending.slice()

        current = next.shift()
        pending = next

        displayRequested()
    }

    function information(title, message) {
        enqueue({
            kind: "information",
            title: title,
            message: message
        })
    }

    function warning(title, message) {
        enqueue({
            kind: "warning",
            title: title,
            message: message
        })
    }

    function error(title, message) {
        enqueue({
            kind: "error",
            title: title,
            message: message
        })
    }

    function question(title, message, callback) {
        enqueue({
            kind: "question",
            title: title,
            message: message,
            callback: callback
        })
    }

    function generation(message, directory, report, canReturn) {
        enqueue({
            kind: "generation",
            title: "生成完成",
            message: message,
            directory: directory,
            report: report,
            canReturn: canReturn
        })
    }

    function resolve(action) {
        if (current === null)
            return

        const item = current

        current = null

        if (item.kind === "question") {
            if (typeof item.callback === "function")
                item.callback(action === "yes")
        } else if (item.kind === "generation") {
            if (action === "openDirectory") {
                tools.openDirectory(item.directory)
            } else if (action === "copyDirectory") {
                tools.copyDirectory(item.directory)
            } else if (action === "openReport") {
                if (item.report)
                    tools.openReport(item.report)
            } else if (action === "returnPreview") {
                if (item.canReturn)
                    returnPreviewRequested()
            }
        }

        Qt.callLater(advance)
    }

    property Connections toolConnections: Connections {
        target: root.tools

        function onInformationRequested(title, message) {
            root.information(title, message)
        }

        function onWarningRequested(title, message) {
            root.warning(title, message)
        }

        function onErrorRequested(title, message) {
            root.error(title, message)
        }

        function onImportConfirmRequested(message) {
            root.question(
                "确认",
                message,
                function(accepted) {
                    root.tools.resolveImportConfig(accepted)
                }
            )
        }

        function onRelaunchConfirmRequested(message) {
            root.question(
                "管理员权限会限制拖放",
                message,
                function(accepted) {
                    root.tools.resolveRelaunch(accepted)
                }
            )
        }

        function onGenerationDialogRequested(
            message,
            directory,
            report,
            canReturn
        ) {
            root.generation(
                message,
                directory,
                report,
                canReturn
            )
        }

        function onCloseRequested() {
            root.closeRequested()
        }

        function onLogRequested(message) {
            root.logRequested(message)
        }

        function onStatusRequested(message) {
            root.statusRequested(message)
        }
    }
}

```


### pro/qml/DropOverlay.qml（98 行）

```qml

import QtQuick
import QtQuick.Controls

Item {
    id: root

    property var api: app.input

    property bool accepting: !app.busy
                             && !api.scanning

    readonly property bool dragActive:
        dropTarget.containsDrag
        && accepting

    z: 10000

    DropArea {
        id: dropTarget

        anchors.fill: parent

        enabled: root.accepting

        onEntered: function(drag) {
            if (!drag.hasUrls) {
                drag.accepted = false
                return
            }

            drag.accepted = root.api.canDrop(
                drag.urls
            )

            if (drag.accepted)
                drag.acceptProposedAction()
        }

        onDropped: function(drop) {
            if (!drop.hasUrls || !root.accepting) {
                drop.accepted = false
                return
            }

            var urls = []

            for (var i = 0; i < drop.urls.length; ++i)
                urls.push(drop.urls[i])

            drop.acceptProposedAction()

            root.api.dropFiles(urls)
        }
    }

    // 纯视觉子层。
    // 不使用 Window、Popup、MouseArea 或第二个 DropArea。
    Rectangle {
        anchors.fill: parent
        anchors.margins: 8

        visible: root.dragActive

        radius: theme.rad3

        color: Qt.rgba(0, 0, 0, 0.16)

        border.width: 2
        border.color: theme.lineStrong

        Rectangle {
            anchors.centerIn: parent

            width: Math.min(
                300,
                parent.width - 24
            )

            height: 80

            radius: 10

            color: Qt.rgba(0, 0, 0, 0.65)

            Text {
                anchors.centerIn: parent

                text: "释放以添加文件"

                color: "white"
                font.pixelSize: 24
                font.bold: true
            }
        }
    }
}

```



---

## 硬约束（已有测试/脚本锚着，违反就红）

1. **不要 emoji**（`tests/test_qml_no_emoji.py`）。
2. 所有 `theme.<ident>` 必须在 theme_map 里（`tests/test_ui_review_regressions.py` 会扫）。
3. `tests/test_pro_main_qml_wiring.py`：
   - Main.qml 里 `readonly property var toolsBridge: tools` 要保留；
   - 不许出现 `tools: tools` 这种自引用（`MainMenuBar { tools: win.toolsBridge }` / `MainNoticeQueue { ... tools: win.toolsBridge }`）；
   - `MainMenuBar.qml` / `MainNoticeQueue.qml` 里必须仍有 `required property var tools`；
   - Main.qml 出现 `tools: win.toolsBridge` 至少 2 次。
4. `tests/test_ui_review_regressions.py::test_compact_log_collapse`：
   - Main.qml 里必须有 `property bool logExpanded`，含「收起日志」「展开日志」两个字样，含 `width < 1000`。
5. **与 `app` bridge 的接口不变**（这些是真 QML 里在用的，不要编造新属性）：
   `app.files`（list）、`app.busy`、`app.state`、`app.status`、`app.progress`、`app.progressMax`、
   `app.themeName`、`app.canRetryFailed`、`app.input.scanning`、`app.strategy.selected`、
   信号 `app.logLine` `app.dialogRequested`，方法 `app.start()` `app.cancel()` `app.addFiles(paths)`
   `app.clearFiles()` `app.removeFiles(paths)` `app.retryFailed()` `app.toggleTheme()`（若有）
   —— 以现有 Main.qml / FileListPanel.qml 里实际用到的为准，其它一律不加。
6. `tools`（MainWindowTools）接口也不变：以现有 Main.qml/MainMenuBar.qml 里调用的 `tools.xxx` 为准
   （如 `tools.openOutput()` `tools.setQuickMode(...)` `tools.quickMode` …）。**先看源码里真用了哪些，就保留哪些**。
7. `app.strategy.selected` 那个「时段策略」主窗按钮：**拿掉**（设计 B7 裁定一）。
   时段策略管理入口：MainMenuBar 里新增「工具」菜单 →「充放时段策略管理...」→ 打开 `strategyManager.openManager()`（Main.qml 里有 id 为 `strategyManager` 的 StrategyManager，已有）。
8. 「切换主题」的常驻按钮也拿掉 → 收到 视图 → 主题。
9. 菜单栏仍要接 FileDialog（`fileDialog` 在 Main.qml 里已有 drag），现有 `MainMenuBar` 的信号/接线按你重写后的结构来，**只要 Main.qml 与它自洽**。
10. 窗口默认 1120×760，min 960×600（按设计 1120×760）。
11. 拖放：`DropOverlay` 保留（FileListPanel / Main.qml 里已有接线按需保留）。
12. 保留 `previewDlg` / `exportDlg` / `mappingDlg` / `noticeDialog` / `strategyManager` / `fileDialog` 的实例化与 `app.dialogRequested` 的接线（这些是流程对话框，不是主窗）。

## 输出格式

每个文件：一行 `### 文件: <relative path>` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，**不要省略**）。
最后附 ≤15 行的「改了什么 / 哪些接口保持」。
