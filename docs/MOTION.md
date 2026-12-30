# LoomGrid 交互与动效规范（Motion 2.0）

> 2026-12-29 · 适用于 Pro / Pro Max QML 工作台。旧版全屏粒子、RippleButton、GlowProgressBar 与 Canvas 蓝图转场已退役。

## 方向：仪器级克制

LoomGrid 是高频、长时间使用的工程工具。动效的职责只有三项：

1. **状态确认**：悬停 / 按下 / 焦点 / 开关有即时但不喧宾夺主的反馈；
2. **空间连续性**：窗口、弹层、侧栏出现和消失时，用户知道它从哪里来、到哪里去；
3. **进度感知**：长任务有稳定、可预期的进度，不用随机闪烁伪造“在忙”。

因此：**不做全屏粒子、不做随机扰动、不做回弹过冲、不缩放整颗按钮导致小字发糊**。
同一时刻只有一个显著的过渡；其余变化使用 90–140ms 的微反馈。

## Token（`lgui/theme.py` → `theme_map()`）

| token | 值 | 使用场景 |
|---|---:|---|
| `motionHover` | 90ms | 悬停、按下的颜色/明度变化 |
| `motionState` | 140ms | 选中、折叠、标签下划线、Toast 入场透明度 |
| `motionEnter` | 220ms | 窗口、页面、面板、弹层入场 |
| `motionExit` | 130ms | 一切退场；退场必须比入场更快 |
| `motionLift` | 6px | 侧栏/面板入场的唯一位移量 |
| `pressShift` | 1px | 按钮按下时文字下沉 |
| `focusRingWidth` | 2px | 键盘焦点环 |

旧 `dur1..4` 仍保留以兼容已有控件。`theme.motionOn` 来自系统“减少动态效果”，
Pro Max 另外读取设置中的「启用界面动效」（存储键沿用 `enable_particles` 以兼容旧配置）。

## 组件规则

- **窗口** `LgWindowFade.qml` / `WindowAnimator.qml`：淡入 + ≤0.8% 缩放；入场 220ms OutCubic，退场 130ms InCubic。Pro Max 主窗顶部可有一次 2px 光缝横扫，作为唯一签名动作，之后不再出现。
- **弹层** `LgPopupIn.qml` / `LgPopupOut.qml`：淡入 + 0.985→1 缩放；不使用 `OutBack`。
- **按钮** `LgBtn.qml`（Pro） / `LgButton.qml` + `WorkButton`（Pro Max）：悬停只变表面与描边；按下只变表面明度并让内容下沉 1px；焦点环独立绘制、90ms 淡入。禁止整按钮缩放。
- **Toast** `Toast.qml` / `ToastManager.qml`：中性表面 + 3px 语义色侧条；入场 10px 上滑淡入（OutCubic），退场 130ms；悬停暂停计时；同文案去重；最多 3 条。
- **进度**：确定进度只平滑填充；不确定进度使用 22–24% 宽的短条，1100–1500ms InOutCubic 往复；`motionOn=false` 时停在起点。
- **侧栏/面板**：只做 opacity + 6px 平移，不逐个动画布局 width；遮罩 140ms 淡入。
- **标签页**：下划线从 60% 展开到 100%，140ms OutCubic；不做全页大缩放。

## 减少动态效果

- 系统关闭动画（`theme.motionOn=false`）→ 所有过渡立即到位，但保留颜色/焦点/文字状态；
- Pro Max「启用界面动效」关闭 → `Motion.animated=false`，同样立即到位；
- 「跳过窗口入场动效」只跳过首次窗口入场，不影响按钮/弹层/Toast。

## 维护禁忌

- 不在 `pro_max/qml/motion/` 重新加入 Canvas 粒子、随机轨迹、全屏 `requestPaint` 循环；
- 不为单个按钮写 `Behavior on scale` 的按压回弹；
- 不使用 `OutBack` 做 Toast/弹层；
- 不为“显得高级”给静态界面增加持续振荡；
- 新增动效先问：删掉它会不会让用户失去状态/空间/进度信息？不会就不加。

## 配色套件（2026-12-30）

`theme_map(name, compact, palette)` 第三参数选择配色；每套都有完整 `light` / `deep` 两套 token。默认 `obsidian`，非法值回退默认。

| key | 名称 | 深色底 / 强调 | 浅色底 / 强调 |
|---|---|---|---|
| `obsidian` | 曜石黄铜（默认） | `#0F1115` / `#C9A45C` | `#F2EEE6` / `#8A6528` |
| `jade` | 墨玉青 | `#0B1211` / `#6FC7AD` | `#EEF2ED` / `#247C66` |
| `copper` | 赤铜岩 | `#12100E` / `#D58A57` | `#F4EFE8` / `#9A532B` |
| `steel` | 冷钢蓝 | `#0D1117` / `#77A9D9` | `#EDF1F5` / `#366A9C` |

- 配置键：Pro `Config.app_set('ui_palette')`，Pro Max `ui_palette`（默认 `obsidian`）。
- 入口：Pro 菜单「主题 → 配色」；Pro Max「视图 → 主题 → 配色」或「系统设置 → 界面配色」。
- bridge：`setPalette(key)` / 属性 `paletteName`（两程序同形）；换配色不覆盖「跟随系统」主题偏好。
- 每套配色的三级文字、按钮字底、选中态对比度均 ≥ 4.5，由 `tests/test_ui_palettes.py` 与 `test_ui_polish_v06.py` 锁定。
- 截图：`python tools/ui_review_shots.py pro --theme deep --palette jade`（支持 obsidian/jade/copper/steel，输出到 `build_release/ui_review/pro_jade` 等）。

### 每套配色自己的设计语言（`PALETTE_STYLES`）

配色不只换色：`theme_map()` 按 `palette` 展开 `accentTop/accentBottom/accentEdge/accentGlow`、`bgTop/bgBottom`、`surfaceTop`、`edgeLight`、`selectionRail(Width)`、`indicatorHeight/Radius`、`accentHoverAlpha/accentPressAlpha`，并覆盖 `radiusCtl/radiusMenu/radiusPanel` 与 `motionHover/motionState/motionEnter/motionExit/motionLift`。

| 配色 | 材质 | 圆角 | 过渡(ms) | 选中轨 | 指示条 |
|---|---|---|---|---|---|
| 曜石黄铜 | 黄铜刻线 | 6/8/10 | 90/140/220/130 | 3px | 3px 圆头 |
| 墨玉青 | 青瓷釉光 | 8/10/14 | 110/180/260/150 | 3px | 3px 圆头 |
| 赤铜岩 | 锻铜岩理 | 5/7/9 | 85/125/195/112 | 2px | 2px 细直 |
| 冷钢蓝 | 拉丝冷钢 | 4/6/8 | 75/115/170/105 | 2px | 2px 细直 |

主按钮/进度/页签/选中轨/窗口光缝/环境光均消费上述 token；详见工作台 `LoomGrid-四套配色设计语言报告-20261230.md`。
