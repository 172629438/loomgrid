# UI 评审 · 图批 4：LoomGrid Pro Max 主流程（深色）

下面 4 张是 LoomGrid Pro Max（PySide6 + QML，深色主题）实际运行截图：

1. pro_max_01_main_empty.png —— 主窗口（空列表，950×700）
2. pro_max_02_mapping.png —— 字段映射对话框（950×680）
3. pro_max_03_preview_data.png —— 预览窗口「数据」页
4. pro_max_04_professional.png —— 专业分析窗口（1260×850，模式 B）

背景：用户说「有些按键设计的太大了」。Pro Max 里大量 Qt Quick Controls 默认 Button 实测 40px 高（字号 14.5 继承）、ToolButton 40、CheckBox 40，主按钮「开始处理」43px。「ActionButton」34px。老版 Fusion 按钮约 28px。
请凭图上实际所见回答（具体到像素数字）：
A. 哪些按钮看着偏大／偏小？40px 的 Button、43px 的主按钮、34px 的 ActionButton，各自应该多少？字号/高度比是否协调？
B. 主窗顶部三行（菜单栏 / 工具栏 / 大标题区）是否浪费垂直空间、重复（比如「添加文件」出现两次）？
C. 预览窗口 4 个页签（竖排图标：数据/曲线/策略/输出）+ 侧栏 + 图表的布局，主次层级清楚吗？哪里失衡？
D. 专业分析窗口左栏 5 个页签（导入/分析/配置/经济/报告）的密度与层级？
E. 3–5 条按优先级排序的具体改法。
