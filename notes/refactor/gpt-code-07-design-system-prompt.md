# LoomGrid UI 重构 · 批 1：设计系统基础件（theme.py + LgBtn + DesignGallery）

你是 LoomGrid（PySide6 6.11 + QML / Qt Quick Controls **Basic**，深/浅双主题）的资深工程师。
我们刚按《LoomGrid Fluent Workspace 1.0》把 UI 设计推倒重来——废弃黑金，改成 Windows Fluent 中性灰阶 + 系统蓝（浅色为基准）。现在由你**写第一批完整代码**（设计系统与公共基础件）。

## 你要产出的 3 个文件（完整文件内容，不是 diff）

### 1. `lgui/theme.py`（重写）

现在的内容见下文「现有源码」。要求：

- 两套新色板（浅色 LIGHT 为基准 / 深色 DEEP），色值如下（必须逐字用）：

| Token | Light | Dark |
|---|---|---|
| bg | #F3F4F6 | #1B1B1B |
| surface | #FFFFFF | #232323 |
| surfaceRaised | #FFFFFF | #2D2D2D |
| surfaceSubtle | #F7F8FA | #282828 |
| surfaceInput | #FFFFFF | #1E1E1E |
| surfaceHover | #E9EDF2 | #343434 |
| surfacePressed | #DFE5EB | #3E3E3E |
| border | #D8DCE2 | #404040 |
| borderSubtle | #E8EBEF | #333333 |
| borderStrong | #838B95 | #858585 |
| textPrimary | #1B1B1B | #F2F2F2 |
| textSecondary | #4D5661 | #C5C5C5 |
| textTertiary | #606975 | #A6A6A6 |
| textDisabled | #9299A3 | #797979 |
| accent | #0067B8 | #60B6FF |
| accentHover | #005DA6 | #80C5FF |
| accentPressed | #004C87 | #42A5F5 |
| onAccent | #FFFFFF | #101820 |
| selection | #DCEEFF | #153C58 |
| selectionHover | #CDE6FC | #1B4C6C |
| selectionInactive | #E8EBEF | #353535 |
| focus | #005FB8 | #8ACBFF |
| disabledBg | #ECEEF1 | #303030 |
| danger | #B42318 | #FF9991 |
| dangerBg | #FDECEB | #412523 |
| dangerFill | #B42318 | #FF9991 |
| onDanger | #FFFFFF | #27100E |
| warn | #875500 | #FFD078 |
| warnBg | #FFF4D6 | #3B301D |
| ok | #176B35 | #79D99A |
| okBg | #E6F5EB | #193725 |
| info | #005FA3 | #8ACBFF |
| infoBg | #EAF4FF | #193449 |

图表色（新增 `chart` 字典/或平铺 token 皆可，至少给出）：
- 浅：负荷 #1976C9 · 平均 #252525 · 光伏 #B86700 · 充电 #007F72 · 放电 #7553BD · 异常 #C3352B · 容量 #A64B82 · 网格 #E1E5EA · 坐标 #4D5661
- 深：负荷 #67B7FF · 平均 #F0F0F0 · 光伏 #FFB457 · 充电 #47D5BC · 放电 #B49BFF · 异常 #FF827A · 容量 #EE94C6 · 网格 #3B3B3B · 坐标 #C5C5C5
- `series`（旧键，QML 图表在用）：给 6 色有序列表，取上面图表色主序列（负荷/光伏/充电/放电/异常/容量）。

**兼容（必须）**：全场还有 40 来个 QML 文件没重写，它们读的是旧 token 名，必须继续在 theme_map 里存在（值映射到新色）：
`bgBase→bg`、`bgPanel→surface`、`bgRaised→surfaceSubtle`（或 surfaceRaised，你定，要自洽）、`lineSubtle→borderSubtle`、`lineStrong→border`、`accentGlow→accentHover`、`accentInk→onAccent`、`success→ok`、`warning→warn`、`danger→danger`、`info→info`、`series`。
字号旧名 `fs1..fs8`、间距 `sp1..sp7`、圆角 `rad1..rad4`、时长 `dur1..dur4`、控件尺度 `ctlXs 26 / ctlSm2 28 / ctlSm 32 / ctlMd 34 / ctlLg 36 / ctlMin 32` —— 全部保留（值别动：有测试断言）。

**新增字体阶梯**（键名直接用 `fDisplay / fPageTitle / fDialogTitle / fSectionTitle / fBody / fBodyStrong / fControl / fTable / fTableHeader / fCaption / fMetric / fMono / fStatus`，值为字号 int/float）：
display 26 / pageTitle 20 / dialogTitle 18 / sectionTitle 15 / body 14 / bodyStrong 14 / control 13 / table 13 / tableHeader 13 / caption 12 / metric 22 / mono 13 / status 12。
**新增度量**（键名自定但语义清楚）：控件高度（标准 32 / 主按钮 36 / 紧凑 28 / 主按钮紧凑 32）、行高（32/26）、工具条高（44/36）、菜单栏高（30/26）、状态栏高（26/22）、页签高（38/32）、输入框高 32、圆角（0/2/3/4 → `radiusWork 0, radiusCtl 2, radiusMenu 3, radiusPanel 4`）。
`theme_map(name='light', compact=False)`：默认 **light**；name 未知时回落 light；compact=True 时返回紧凑档度量（`compact` 也作为一个 token 返回 True/False，QML 可读）。

### 2. `pro/qml/LgBtn.qml`（重写，API 保持）

现有调用方这样用它：
```qml
LgBtn { text: "开始处理"; variant: "primary"; onClicked: ... }
LgBtn { text: "取消"; variant: "danger" }
LgBtn { text: "清空"; variant: "ghost"; size: "sm" }
LgBtn { text: "…"; variant: "secondary"; enabled: false }
```
必须仍然有 `variant`（primary / secondary / ghost / danger）和 `size`（sm / md / lg，默认 lg）两个属性。

新规范（Fluent）：
- 高度：primary 36（紧凑 32）；secondary/danger 32（紧凑 28）；ghost 32 但左右内边距 10；`size: "sm"` → 28、`md` → 28、`lg` → 32（兼容旧三档，用新的紧凑/标准 token 也行——只要视觉是 Fluent 的克制感）。
- 圆角 2；字号 13；font.weight：primary 用 DemiBold，其余 Normal（**不再全部加粗**）。
- 颜色：primary = `theme.accent` / hover `accentHover` / pressed `accentPressed` / 文字 `onAccent` / disabled `disabledBg` + `textDisabled`；secondary = `theme.surface` + 1px `theme.border`（hover `surfaceHover`，pressed `surfacePressed`）；ghost = 透明（hover `surfaceHover`）；danger = 透明 + `danger` 文字 + `border`（hover `dangerBg`）。
- 焦点环：`visualFocus` 时 2px `theme.focus` 外框（外扩 2px）。
- 保留：`Behavior on color`（`theme.dur1`）、`HoverHandler`（PointingHandCursor）、按下反馈。
- 不要渐变、不要发光、不要 scale 动画（除非很克制）。

### 3. `pro/qml/DesignGallery.qml`（新建）

一个**独立可加载**的展示页（`Window` 或 `ApplicationWindow`，标题「LoomGrid 设计系统 · DesignGallery」），给截图验收用：
- 不依赖 `app`/`tools` 等 context property，只依赖 `theme`（可以是外部传进来的 theme map；若没有就自己 fallback）。
- 展示：色板（bg/surface/border/text 三级/accent/语义色）、字阶（display→status 全部）、按钮（primary/secondary/ghost/danger × 正常/hover 文字注释/disabled）、输入框、复选框、页签（文本+底部激活线）、表格表头+两行、提示条（info/ok/warn/danger 四色）、状态栏。
- 用 `theme.*` token；布局用 Row/Column/GridLayout，不要绝对坐标堆。
- 不要 emoji。

## 技术事实（照此写，不要猜）

- `theme` 是 QML context property（QVariantMap，来自 `theme_map`）；改 theme 通过 `engine.rootContext().setContextProperty('theme', theme_map(name))` 重设（已有代码）。
- `QT_QUICK_CONTROLS_STYLE=Basic`。
- QML 里颜色只能 `theme.xxx`，不要硬编码 hex（DesignGallery 的色卡标题可以用 token 名）。
- 测试会扫描所有 QML 里 `theme.<ident>` 必须在 theme_map 的键里（tests/test_ui_review_regressions.py），所以用了新键要确保 theme_map 里有。
- 不要动其他文件；不要引入新依赖。

## 现有源码（供对照，不要照抄旧值）

### lgui/theme.py

```python
DEEP = {
    'name': 'deep',
    'bgBase': '#0A0C11',
    'bgPanel': '#11141C',
    'bgRaised': '#181D28',
    'lineSubtle': '#14FFFFFF',
    'lineStrong': '#29FFFFFF',
    'textPrimary': '#F2F4F8',
    'textSecondary': '#ADB6C6',
    'textTertiary': '#8994A6',
    'accent': '#E3B341',
    'accentGlow': '#FFD98A',
    'accentInk': '#1A1408',
    'success': '#3FB984',
    'warning': '#E3A008',
    'danger': '#EA5559',
    'info': '#4C9AE8',
    'series': ['#E3B341', '#4C9AE8', '#3FB984', '#C66BE0', '#E5484D', '#5BC8D6'],
}
LIGHT = {'name': 'light', 'bgBase': '#F3F5F8', 'bgPanel': '#FFFFFF', 'bgRaised': '#F7F9FC', 'lineSubtle': '#290F233C', 'lineStrong': '#450F233C', 'textPrimary': '#0E1624', 'textSecondary': '#4A5A6E', 'textTertiary': '#5F6F84', 'accent': '#1F6FB2', 'accentGlow': '#55A5E0', 'accentInk': '#FFFFFF', 'success': '#1F7A4D', 'warning': '#8A5A00', 'danger': '#C0392B', 'info': '#1F6FB2', 'series': ['#B97F0F', '#1F6FB2', '#1F7A4D', '#7B3FA0', '#C0392B', '#1E7F8C']}
_FS = {'fs1': 10.5, 'fs2': 12.5, 'fs3': 14.5, 'fs4': 16, 'fs5': 18, 'fs6': 22, 'fs7': 28, 'fs8': 34}
_SP = {'sp1': 4, 'sp2': 8, 'sp3': 12, 'sp4': 16, 'sp5': 24, 'sp6': 32, 'sp7': 48}
_RD = {'rad1': 4, 'rad2': 8, 'rad3': 12, 'rad4': 16}
_DUR = {'dur1': 120, 'dur2': 200, 'dur3': 320, 'dur4': 480}
_CTL = {'ctlXs': 26, 'ctlSm2': 28, 'ctlSm': 32, 'ctlMd': 34, 'ctlLg': 36, 'ctlMin': 32}
THEMES = {'deep': DEEP, 'light': LIGHT}
def theme_map(name='deep'): ...  # 合并上面各 dict
```

### pro/qml/LgBtn.qml

```qml
import QtQuick
import QtQuick.Controls

Button {
    id: b
    property string variant: "secondary"
    property string size: "lg"
    height: size === "sm" ? theme.ctlXs
          : size === "md" ? theme.ctlSm2
          : theme.ctlSm
    leftPadding: 14
    rightPadding: 14
    font.pixelSize: theme.fs3
    font.weight: Font.DemiBold
    background: Rectangle {
        radius: theme.rad2
        color: !b.enabled ? theme.bgRaised
             : b.variant === "primary" ? theme.accent
             : b.variant === "danger" ? theme.danger
             : theme.bgRaised
        border.width: 1
        border.color: !b.enabled ? theme.lineSubtle
                    : b.variant === "primary" ? theme.accent
                    : b.variant === "danger" ? theme.danger
                    : (b.hovered ? theme.accent : theme.lineSubtle)
        opacity: b.enabled ? 1.0 : 0.9
        Behavior on color { ColorAnimation { duration: theme.dur1 } }
        Behavior on border.color { ColorAnimation { duration: theme.dur1 } }
        Behavior on opacity { NumberAnimation { duration: theme.dur1 } }
    }
    scale: b.down ? 0.97 : 1.0
    Behavior on scale { NumberAnimation { duration: theme.dur1 } }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: Text {
        text: b.text
        font: b.font
        color: !b.enabled ? theme.textTertiary
             : b.variant === "primary" ? theme.accentInk
             : b.variant === "danger" ? "#FFFFFF"
             : theme.textPrimary
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
}
```

## 输出格式

对每个文件：
1. 一行 `### 文件: <relative path>`
2. 一个 ```` ```python ```` 或 ```` ```qml ```` 完整代码块（**完整文件**，从头到尾，不要省略号）。
3. 最后附一段 ≤10 行的「变更要点 / 兼容说明」。

不要写多余的方案讨论。直接上代码。
