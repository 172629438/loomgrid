# ADR-0004 · 动效与交互设计系统（Pro Max）

| 项 | 值 |
|---|---|
| 状态 | 已定稿 |
| 日期 | 2026-12-24 |
| 适用 | `pro_max/qml/**` + `lgui/` 动效底座（Pro 共用底座，但 Pro 只用 §3 的基础档） |
| 来源 | Ultra v3.2.10 的 13 个动效组件（账本 1 段）—— 拆掉重做，不是照抄 |

---

## 1. 三条铁律

1. **动效答三问**：从哪来 / 发生了什么 / 下一步去哪。答不出的删。
2. **只动合成器能扛的**：`transform`（位移/缩放/旋转）与 `opacity`；不改 `width/height/x/y` 的逐帧补间（会触发布局）。
3. **60 fps 是底线**：平均 ≥ 55 fps，无 > 32 ms 的长帧；`reduced-motion` 下全部归零（关动画，不关反馈）。

---

## 2. 时间与曲线（在 ADR-0002 的 `dur-*` 上加「编排」）

| 层 | token | 值 | 用在哪 |
|---|---|---|---|
| 微 | `dur-1` | 120 ms | hover 亮起、按下回弹、焦点环 |
| 标 | `dur-2` | 200 ms | 开关、折叠、tab 下划线 |
| 浮 | `dur-3` | 320 ms | 抽屉/弹窗/Toast 进出 |
| 幕 | `dur-4` | 480 ms | 页面切换、启动揭幕 |
| 编 | `stagger-1` | 24 ms | 列表项依次入场（≤ 12 项有 stagger，多了取消） |
| 编 | `stagger-2` | 60 ms | 大数字/指标卡逐张落位 |
| 弹簧 | `spring-1` | `damping 0.82 · mass 1 · stiffness 380` | 拖拽吸附、抽屉回弹 |
| 弹簧 | `spring-2` | `damping 0.6 · mass 1 · stiffness 520` | 弹层「弹出」的一点点过冲（只用一次，不晃） |

曲线：`ease-std` `cubic-bezier(.2,.8,.2,1)` · 进场 `ease-out` `cubic-bezier(.16,1,.3,1)` · 退场 `ease-in` `cubic-bezier(.4,0,1,1)`。

---

## 3. 编排（Choreography）

### 3.1 启动（Splash → 主窗）

```
Splash（无边框小窗，0.0–1.2s）
  0.00 底：黑金渐变底线（deep）/ 冰蓝玻璃（light）
  0.10 楼线（logo 的一根线）从左抽到右，480ms，ease-out
  0.35 版本号 / 一句话定位淡入（dur-2）
  0.80 "预热完成" → 主窗 ready
  1.00 Splash 整体淡出 200ms → 主窗首屏元素进场
主窗首屏：侧栏 → 顶栏 → 内容区（stagger-2，逐块 60ms）
```

- Splash 期间后台静默做延迟导入（matplotlib 等）——**启动时间感被动画盖住**，这是设计的初衷。
- 旧 `SplashAnimation` 的教训：**`closeEvent` 必须恢复 `gc.enable()`**（旧版漏了，GC 永久被关）。

### 3.2 转场（三个）

| 转场 | 什么时候 | 做了什么 |
|---|---|---|
| **Blueprint 蓝图转场** | 空闲 → 开始处理 | 一条水平蓝图线把主窗「一分为二」，上一屏向下退场、下一屏从线上展开（不是整页滑动） |
| **映射进度转场** | 文件进 Mapping | 文件图标从列表飞入映射区（FLIP），映射区面板从 0.96 缩放到 1 |
| **结果揭幕** | 分析完成 | 结果卡自上而下 stagger 落位；数字从 0 滚到值（count-up 480ms，仅数值类）；曲线沿 x 轴描出来（reveal 480ms，只描一次） |

### 3.3 微交互（每个都算「状态的样子」）

| 交互 | 反馈 |
|---|---|
| 按压 | 按钮下沉 1px + 亮度 −6%，松手 120ms 回弹 |
| hover | 描边提亮（deep：`line.strong`→`accent` 30% 混）；卡片上浮 1px |
| 焦点 | 2px `accent` 环 + 2px 偏移，带 120ms 淡入（不是忽然出现） |
| 拖拽 | 卡片抬起：`scale 1.02` + 阴影 `el-2`→`el-3`；落位 `spring-1` |
| 进度 | 进度条走 determinate（不虚标），旁边写「12 / 48 个文件」与 ETA |
| Toast | 右上滑入 320ms，5s 自动收，hover 暂停计时 |
| 错误 | 输入框红边 + 下方一行字（不抖、不弹窗）；只有「操作失败」才用 Toast，且带「重试」按钮 |

---

## 4. 旧 13 个动效组件的去向

| 旧（Ultra） | 新（Pro Max） |
|---|---|
| `RippleButton` | `lgui` Button 的 `ripple` 态（QML `MultiEffect` + ShaderEffect 画波） |
| `GlowProgressBar` + `HslAnimator` | `ProgressBar` 的 `glow` 变体（只 deep 主题；light 不发光） |
| `ParticleOverlay` / `WindowAnimator` | 只给「首启」与「分析完成」两个时刻用（不常驻，不挡鼠标 → 必须 `enabled: false` / 穿透） |
| `Toast` / `ToastManager` | `lgui` Toast（最多 3 条，右上角，排队） |
| `Anim`（GSAP 风 Qt 动画工厂） | QML `NumberAnimation` / `SpringAnimation` / `Behavior`（不再手写 QPropertyAnimation 工厂） |
| `AnimatedDialog` | `lgui` Dialog 的进出（`dur-3`，scrim 淡入 0.16s，内容 0.96→1 缩放） |
| `SplashAnimation` | §3.1 启动编排 |
| `BlueprintTransition` | §3.2 蓝图转场 |
| `MappingProgressTransition` | §3.2 映射进度转场 |
| `TourOverlay` | 首启 3 步引导（可跳过、只出现一次；键盘可走完） |
| `DataBus` / `WorkflowOrchestrator` | 删除，改 QML 信号（见 ADR-0003 §D3） |

---

## 5. 交互规范（Pro Max 专属，Pro 只留基础）

### 5.1 键盘

- 全局：`Ctrl+O` 选文件 · `Ctrl+Enter` 开始 · `Esc` 关弹层/取消选择 · `F1` 帮助 · `Ctrl+1..4` 高亮档位（沿用旧版） · `←/→` 翻组 · `Ctrl+滚轮` 缩放。
- 表格/树：方向键、`Home/End`、`Space` 勾选、`Shift+Space` 连选。
- 任何新交互都要有键盘路径；纯鼠标的控件不许进。

### 5.2 拖拽

- 整窗可拖入（等价旧 `DropOverlay`：高亮层鼠标穿透）。
- 拖入高亮：边框 2px `accent` + 背景 8% `accent` 的淡光（`dur-2`）。

### 5.3 忙碌与取消

- 长任务：(进度 + 具体计数 + ETA + 取消) 四件套，缺一不可。
- 取消：立即置灰按钮 + 一行「正在取消…」；取消后到 `Cancelled` 态，**不弹错误框**。
- 任何超过 300 ms 的操作都要有「它开始了」的反馈。

### 5.4 三模式（专业分析的 A / B / C）

- 模式切换用 `SegmentedControl`：切换时右栏内容 `dur-3` 交叉淡入（`opacity` 0→1，位移 12px）。
- 模式不可用（缺条件）→ 禁用 + Tooltip 说明缺什么（旧版 `on_enter` 的前置校验照搬）。

### 5.5 诊断 13 步

- 14 个节点（起/13 步）的竖向进度轴：**步骤标题 + 一句话结论**（不是只转圈）。
- 每步完成 → 该步节点亮起（`dur-2`），有数字的步出数字。
- 任一步 gate 不过 → 轴变黄、停在那一步，给一句「为什么停 + 怎么补」。

### 5.6 数据可视（动效仅 3 种用法）

1. **描线**：曲线首次出现沿 x 轴描（480ms，只一次）。
2. **长大**：柱/条从 0 长到值（`stagger` 24ms）。
3. **滚动数字**：仅关键指标卡（480ms count-up，同时保留最终值文本，不依赖动画）。

不做：3D 旋转、粒子暴风雪、持续跳动（抖动数字会被小老板当成 bug）。

---

## 6. 无障碍与降级

- `reduced-motion`（Qt `QStyleHints.showIsFullScreen` 无此法 → 读系统设置 `SystemParametersInfo(SPI_GETCLIENTAREAANIMATION)`）为真时：
  动画时长归 0；`spring-*` 无效；循环环境动效停；状态变化仍有即时反馈（颜色/文字）。
- 所有信息不能只靠颜色（配图标/文字）。
- 动效不得阻塞操作：任何进场动画期间输入依然生效（不等动画播完）。

---

## 7. 验收闸门（动效）

| 闸门 | 判据 |
|---|---|
| 帧率 | 首屏进场 / 转场 / 大表滚动 三段录 60 帧采样：平均 ≥ 55 fps，最大帧间隔 ≤ 32 ms |
| 降级 | 开 `reduced-motion`：无任何 transition 时长 > 0（脚本枚举 `Animation.duration`） |
| 无遮挡 | 所有 overlay 在非活跃时 `enabled: false` 且 `visible: false`（不许留隐形玻璃罩——设计法度 §5 的老事故） |
| 键盘走通 | 选区→映射→预览→导出 全程无鼠标 |
| GC | 进出 Splash / 关闭动画后 `gc.isenabled()` 为真（旧版事故的回归钉） |
