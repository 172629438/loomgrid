# LoomGrid Pro / Pro Max UI 布局与控件尺寸评审（GPT-6.3 Astra）

你是资深桌面软件 UI/UX 设计评审。请评审 LoomGrid Pro / Pro Max（PySide6 + QML，Qt Quick Controls "Basic" 风格，深/浅双主题）的窗口布局与控件尺寸。

## 背景

旧版（Fusion v2.3.40，QtWidgets + QSS；Ultra v3.2.10 同族）：QPushButton 规则 border-radius 4px、padding 5px 14px、font-weight bold，默认 9pt 系统字体（≈12px），按钮高 ≈ 28px。
旧版窗口：主窗 900×600（min 同）；MappingDialog 850×620（min 820×600）；PreviewDialog 1200×800（min 1000×650）；ExportConfirmDialog 1100×700（min 900×600）；ProfessionalWindow 950×700（min 同）；ProfessionalModeDialog min 500×400；SimulationConfigDialog min 650×520；PVFeedbackDialog min 700×500；策略管理 550×400（min 520×400）。

新版 Pro（QML，token 化主题）：字号 fs1=10.5 / fs2=12.5 / fs3=14.5 / fs4=16 / fs5=18（px）；按钮组件 LgBtn 高 32、左右 padding 14、字号 fs3；CheckBox 行实测 40 高（Qt 默认，由 14.5px 字号推出）；主窗 1120×760（min 960×620）；MappingDialog 在主窗内弹（自适应）；PreviewDialog 1200×800（min 1000×650）；ExportConfirmDialog 1100×700（min 900×600）；ProfessionalWindow 1220×860（min 950×700）；ProfessionalModeDialog 590×530（min 500×460）。

新版 Pro Max（QML）：主窗 950×700（min 900×650）；大量「Qt Quick Controls Basic」默认 Button 高 40（font.pixelSize 14.5 继承）、ToolButton 40、CheckBox 40；主操作「开始处理」43（宽 321，Layout.fillWidth）；ProfessionalWindow 里 ActionButton 34；StrategyButton 36；PreviewDialog 1400×900（min 1000×650），结构=左侧 62px 竖向图标页签（数据/曲线/策略/输出）+ 455px 侧栏 + 图表区三栏；ProfessionalWindow 1260×850（min 950×700），左侧 4 页签（导入/分析/配置/经济/报告）+ 右侧结果区；auxiliary dialogs 760×690 / 800×560 / 640×580 / 820×560；MappingDialog 950×680；ExportConfirmDialog 1100×700；策略管理 550×420。

实测摘录（离屏 QML 量控件）：Pro 主窗控件族：LgBtn 32（5 个），CheckBox 40（9 个）；Pro Max：窗口内 Button/ToolButton/CheckBox 几乎清一色 40（Basic 默认），ActionButton 34，StrategyButton 36，主按钮 43。

小老板的反馈（原话）：「我觉得现在的窗口布局设计，有些按键设计的太大了，当然也有可能是我分辨率或者系统缩放设置的问题」「要把两个程序的 UI 设计打磨到极致……无论是浅色还是深色主题，每一个界面，每一个元素，每一个控件，都要好好设计，不能太大也不能太小，要正正好好，并且要看得清，分得清。」他还说「重构之后的窗口布局设计还不如之前」。

我们刚定了一组控件高度 token：ctlSm=32（紧凑/复选框行）、ctlMd=34（标准按钮/输入框）、ctlLg=36（主操作）、ctlMin=32（最小可点区）。请顺便评判这组值。

## 请逐条回答（要具体、可执行，不要空话）

1. 「按键太大」最可能来自哪几处？对照旧版 ≈28px QSS 按钮，给出你建议的规格（标准/小/主按钮：高度、字号、水平 padding、圆角），并说清 Pro 的 32 与 Pro Max 的 40/43 各该落到多少。
2. 新版主窗（左文件栏 380 宽 + 右状态/日志 + 底按钮行）与旧版单列竖排比，哪些地方在「主次层次 / 分组 / 密度」上反而可能不如旧版？给具体改法。
3. Pro Max 预览窗口从旧版的「左侧滚动参数 + QGroupBox 分组」改成了 4 个图标页签（数据/曲线/策略/输出），怎么避免「找不到设置」的落差？
4. 两个程序的对话框（Mapping / ExportConfirm / ProfessionalWindow / auxiliary 4 件）在层级和尺寸上的建议；Pro Max 的辅助对话框 640~820 宽，相对主窗 950×700 是否过大？
5. 「分辨率 × 系统缩放」：逻辑可用区 = 分辨率 / 缩放。请给支持门槛建议（对照这些组合：1280×720@100%=1280×720、1366×768@125%=1093×614、1920×1080@125%=1536×864、1920×1080@150%=1280×720、1920×1080@200%=960×540、2560×1440@150%=1707×960 等）。
6. 当前 Pro 主窗 min 960×620 在 16 个组合里有 7 个放不下（如 1366×768@125% 逻辑 1093×614、1920×1080@200% 逻辑 960×540）。你建议：(a) 直接降 minimum size；(b) 做 compact 响应式；(c) 声明不支持这些组合。怎么权衡，门槛画在哪？
7. 深/浅双主题的对比度与视觉层级，给 3 条最关键的检查项（WCAG AA：正文 ≥4.5:1，大文本 ≥3:1）。

请用中文，分条作答；每条先给结论，再给依据。
