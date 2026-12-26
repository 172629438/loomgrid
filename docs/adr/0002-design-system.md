# ADR-0002 · 设计系统 v1（Pro / Pro Max 共用）

| 项 | 值 |
|---|---|
| 状态 | 已定稿 |
| 日期 | 2026-12-24 |
| 适用 | `pro/qml/**`、`pro_max/qml/**` 的全部视图与组件 |
| 一句话 | **双主题、一套 token；写样式只准引用 token，不准内联生值。** |

---

## 1. 两个主题（双基调，可切）

| | `deep`（默认）| `light` |
|---|---|---|
| 基调 | 黑金发光（夜色里的仪器） | 极简冰蓝玻璃（白昼的纸面） |
| 气质 | 深底 + 金线勾边 + 克制的发光 | 冷白玻璃 + 冰蓝描边 + 极薄阴影 |

### 1.1 颜色 token（含实测对比度，WCAG 2.x）

| token | `deep` | 对比度 | `light` | 对比度 |
|---|---|---:|---|---:|
| `bg.base` | `#0A0C11` | — | `#EEF3F9` | — |
| `bg.panel` | `#11141C` | — | `#FFFFFF` | — |
| `bg.raised` | `#161A24` | — | `#F7FAFD` | — |
| `line.subtle` | `rgba(255,255,255,.08)` | — | `rgba(15,35,60,.16)` † | — |
| `line.strong` | `rgba(255,255,255,.16)` | — | `rgba(15,35,60,.27)` † | — |
| `text.primary` | `#F2F4F8` | 16.72 / panel | `#0E1624` | 18.12 / panel |
| `text.secondary` | `#A8B0C0` | 8.45 / panel | `#4A5A6E` | 7.05 / panel |
| `text.tertiary` | `#7F8898` | 5.15 / panel | `#5F6F84` | 5.13 / panel；4.60 / base |
| `accent` | `#E3B341`（金） | 9.46 / panel | `#1F6FB2`（冰蓝） | 5.28 / panel；4.74 / base |
| `accent.glow` | `#FFD98A` | 仅装饰/发光 | `#55A5E0` | 仅装饰 |
| `accent.ink` | `#1A1408` | 9.40 on accent | `#FFFFFF` | 5.28 on accent |
| `success` | `#3FB984` | 7.44 | `#1F7A4D` | 5.32 |
| `warning` | `#E3A008` | 8.15 | `#8A5A00` | 5.93 |
| `danger` | `#E5484D` | 4.70 | `#C0392B` | 5.44 |
| `info` | `#4C9AE8` | 6.22 | `#1F6FB2` | 5.28 |

> 2026-12-26 对比度审计（`tools/ui_contrast_audit.py`）：deep `danger` 原 `#E5484D` 在 `bg.raised` 只有
> 4.44:1（AA 正文 4.5 差一丝）→ 提亮 `#EA5559`（bg.raised 4.92 / bg.panel 5.21 / bg.base 5.53）。
> `series` 第 5 色是数据色（曲线用），不变。

**硬规矩**

- 正文文字 ≥ 4.5:1，大字（≥24px 或 ≥18.66px 且 700+）≥ 3:1。`text.tertiary` 是**下限**（5.1:1），不许再淡。
- 金色 / 冰蓝是**引**（边线、焦点、选中、强调），不是大面积底色；`accent.glow` 只进发光/渐变，不写字。
- 语义色不得当装饰用；「红=错、黄=警告、绿=成功、蓝=信息」全局一致。
- 曲线数据色（`series.1..6`，只在绘图与图例里用）：
  `#E3B341` `#4C9AE8` `#3FB984` `#C66BE0` `#E5484D` `#5BC8D6`（deep）；light 用同 hue 的深一档。

### 1.2 发光与玻璃（两支各一条，不许混）

- **deep 的发光** = `accent.glow` 的 16–24px 外发光 + 1px 金线；只给「选中/主按钮/焦点」。
- **light 的玻璃** = `bg.panel` 92% 不透明 + 1px `line.subtle` + 0 2px 8px `rgba(15,35,60,.06)`；不做模糊叠加。
- 禁止在 deep 上叠玻璃效果，禁止在 light 上叠辉光。

---

## 2. 字阶（只准取这 8 个数）

| token | px | 用在哪 |
|---|---:|---|
| `fs-1` | 10.5 | 眉标、图注编号、mono 标签 |
| `fs-2` | 12.5 | 小注、导航、表格辅助列 |
| `fs-3` | 14.5 | 按钮、表格、正文（默认） |
| `fs-4` | 16 | 正文加粗区、表单主值 |
| `fs-5` | 18 | 小标题、关键数值 |
| `fs-6` | 22 | 区块标题、大数 |
| `fs-7` | 28 | 窗口内主标题 |
| `fs-8` | 34 | 封面式空状态标题（仅首页） |

- 字体族：`Microsoft YaHei UI`（中文）/ `Segoe UI`（拉丁）/ 数字与编号、时间、文件名为 `JetBrains Mono`（缺失回退 `Consolas`）。
- 行高：单行控件 1.2；段落 1.55；表格 1.3。
- 字重：400 / 600 / 700 三档，不分更多。
- 数字列一律 `tabular-nums` + 右对齐。

---

## 3. 间距 / 圆角 / 层级

- 间距：`4 8 12 16 24 32 48`（8 的倍数为主，4 做细缝）。**不许出现 6、10、14 这类生值**（除非在 1px 线宽里）。
- 圆角：`r-1 4`（输入/小件）· `r-2 8`（卡片）· `r-3 12`（对话框）· `r-4 16`（大浮层）· `r-full`（药丸）。
- 密度两档：`compact` 行高 28（默认，高信息密度）· `cozy` 行高 36（触屏/演示）。
- 层级（阴影，仅 light 用）：`el-0 无` · `el-1 0 1px 2px rgba(15,35,60,.06)` · `el-2 0 4px 16px rgba(15,35,60,.10)` · `el-3 0 12px 40px rgba(15,35,60,.16)`。
- 布局栅格：主窗左侧栏 260（可折到 56），内容区最小 960；对话框最大宽度 720（宽表 1080）。

---

## 4. 动效 token（Pro 用四档，Pro Max 另有 ADR-0004）

| token | 值 | 用在哪 |
|---|---|---|
| `dur-1` | 120 ms | 颜色、描边、微位移（hover/press） |
| `dur-2` | 200 ms | 展开、折叠、tab 切换 |
| `dur-3` | 320 ms | 弹层进出、抽屉 |
| `dur-4` | 480 ms | 页面级切换、首屏 |
| `ease-std` | `cubic-bezier(.2,.8,.2,1)` | 默认 |
| `ease-out` | `cubic-bezier(.16,1,.3,1)` | 进场 |
| `ease-in` | `cubic-bezier(.4,0,1,1)` | 退场 |

- 只答三问：从哪来 / 发生了什么 / 下一步去哪。答不出删掉。
- `prefers-reduced-motion`（系统「减少动态效果」）开启时：`dur-*` 归 0，弹簧与循环动效关。
- 循环环境动效（呼吸光、转圈）不进四档，且必须可关。

---

## 5. 组件清单（v1 必须齐全的 22 个）

| 组件 | 变体 / 要点 |
|---|---|
| Button | primary / secondary / ghost / danger；带 `loading` 态（按钮内 spinner，禁用重复点） |
| IconButton | 28×28 / 32×32，hover 底 `rgba(255,255,255,.06)` |
| Input | 左图标、清除、错误态红边 + 一行错误文案（不弹框） |
| Select | 下拉用 Popup；键盘可开、可上下选 |
| Checkbox / Radio / Switch | 三件套齐；Switch 只用于「开/关即生效」的开关 |
| SegmentedControl | ≤ 5 项；选中用 accent 底线 |
| Tabs | 下划线式；`tab` 键可切 |
| Slider | 数值 + 步进；拖拽中显示数值气泡 |
| Tree | 分组树（资产→月份）；三态复选框（全选/半选/未选） |
| Table | 表头吸顶、列宽可拖、虚拟滚动（`TableView` + delegate） |
| Card | `bg.panel` + `r-2` + `line.subtle`；可点卡片 hover 提亮 |
| Dialog | 模态；焦点陷阱；Esc 关（仅非破坏性）；主按钮在右 |
| Drawer | 右侧滑出（预览参数/导出确认）；可 pin |
| Toast | 右上角，最多 3 条，`dur-3` 进出，5s 自动收 |
| Tooltip | 延迟 400ms 出现；帮助文案 brief；点击看 detail（沿用 `HELP_TEXTS`） |
| ProgressBar | determinate + indeterminate；条高 4 |
| Spinner | 16/24 两档；颜色 = accent |
| Skeleton | 仅用于「首次加载」；不用于刷新 |
| Badge / StatusPill | 状态药丸（成功/警告/失败/进行中） |
| EmptyState | 图标 + 一句人话 + 一个动作按钮（不许只写「暂无数据」） |
| HelpTip | `?` 圆点（14×14），悬停 brief、点击 detail —— 对应旧 `HelpIcon` |
| DropZone | 拖入高亮层（对应旧 `DropOverlay`），鼠标穿透 |

---

## 6. 六态（每个可交互件都要能回答这六问）

`rest · hover · pressed · focus-visible · disabled · loading`

- **focus-visible**：`2px accent` 描边 + `2px` 偏移，全局统一；不许 `outline: none`。
- **pressed**：整体下移 1px（或亮度 −6%），不许只变色不反馈。
- **disabled**：不降到「看不清」——`opacity .45` 仍须 ≥ 3:1 可辨。
- **loading**：按钮内 spinner（不许整屏遮罩）；Table 行级 loading 用骨架。
- **hover**：任何改 color/border/background 的规则必须带 `dur-1` 过渡。

---

## 7. 文案与双语

- 中文在上、英文在下（小字）：主标题与关键动作双语；表格/表单单语中文（英文作 tooltip 副注）。
- 错误文案：说人话 + 给出路（例：「这列没有读到数值：可能是表头行选错了 → 改表头行」）。
- 不用「请稍候」「正在努力」这类空话；进度写具体的（「解析 12/48 个文件」）。

---

## 8. 验收闸门（视觉/可达性）

| 闸门 | 判据 |
|---|---|
| 对比度 | §1.1 表里所有前景/背景组合实测 ≥ 4.5:1（大字 ≥ 3:1）；写脚本扫描 QML 里的 `color:` 组合 |
| 焦点 | 每个可交互控件 Tab 可达、focus 可见（脚本遍历 `activeFocus`） |
| 键盘 | 主流程（选文件 → 映射 → 预览 → 导出）纯键盘走通 |
| 双主题 | 两主题各截 5 张主屏，无「白底白字/黑底黑字」 |
| 缩放 | 100% / 125% / 150% / 175% 四档无破版、无截断 |
| 减少动效 | 开 `reduced-motion` 后无位移动画，无循环动效 |

> † 2026-12-26 GPT 看图（浅色）：背景/控件/边框过近 → 浅色 line.subtle .10→.16、line.strong .18→.27（深色不变）。
