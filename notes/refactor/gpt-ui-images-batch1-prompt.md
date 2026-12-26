# UI 评审 · 图批 1：LoomGrid Pro 主流程（深色）

你是资深桌面软件 UI/UX 设计评审。下面 4 张是 LoomGrid Pro（PySide6 + QML，Qt Quick Controls Basic，深色主题）实际运行截图：

1. pro_01_main_empty.png —— 主窗口（空列表）
2. pro_02_mapping.png —— 字段映射对话框
3. pro_03_preview.png —— 负荷曲线预览与设置窗口
4. pro_05_export_confirm.png —— 生成确认清单

背景：老版 Fusion v2.3.40 是 QtWidgets + QSS（QPushButton padding 5px 14px、约 28px 高、12px 字号）。用户评价：「重构之后的窗口布局设计还不如之前」「有些按键设计的太大了」「要每个界面、每个元素、每个控件正正好好，看得清、分得清」。
现状：LgBtn 高 32px（左右 padding 14，字号 14.5px）；CheckBox 行 40px；字号阶梯 fs1=10.5/ fs2=12.5 / fs3=14.5 / fs4=16 / fs5=18 px。

请凭图上实际所见回答（具体到尺寸数字，不要空话）：
A. 哪些按钮/控件在图上看着偏大或偏小？LgBtn 32px、CheckBox 40px、字号 14.5px 各自是否合理，应该多少？
B. 每个窗口的主次层级（主按钮/次按钮/标题/分组）有没有不清或失衡的地方？
C. 间距、对齐、留白有没有明显问题？
D. 深色主题下对比度/可读性有没有不够的地方？
E. 给 3–5 条按优先级排序的具体改法。
