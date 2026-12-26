# LoomGrid UI「高级感 / 设计感」升级方案（GPT-6.3 Astra，看图）

你是资深视觉设计总监。下面 6 张是 LoomGrid Pro / Pro Max（PySide6 + QML，Qt Quick Controls Basic，深/浅双主题）的真实运行截图：

1. pro_01_main_empty.png —— Pro 主窗（深）
2. pro_03_preview.png —— Pro 预览窗（深）
3. pro_max_04_professional.png —— Pro Max 专业分析窗（深）
4. pro_light_01_main_empty.png —— Pro 主窗（浅）
5. pro_light_03_preview.png —— Pro 预览窗（浅）
6. promax_light_04_professional.png —— Pro Max 专业分析窗（浅）

背景：老板反馈「UI 设计的还是不够有高级感和设计感」。之前已经做过一轮：控件尺寸 token 化（ctlSm 32/ctlMd 34/ctlLg 36/ctlXs 26/ctlSm2 28）、Pro Max 40px 默认按钮压到 34/32、浅色边框加深（line .10→.16）、预览页签选中态 accent 底。
主题 token（可引用）：深 bgBase #0A0C11 / bgPanel #11141C / bgRaised #161A24 / accent #E3B341 / accentGlow #FFD98A / textPrimary #F2F4F8 / textSecondary #A8B0C0 / textTertiary #7F8898；浅 bgBase #EEF3F9 / bgPanel #FFFFFF / bgRaised #F7FAFD / accent #1F6FB2。字号 fs1 10.5 / fs2 12.5 / fs3 14.5 / fs4 16 / fs5 18 / fs6 22 / fs7 28。

请回答（要具体到「改哪个 token / 哪个组件 / 改到什么数值」，不要泛泛而谈）：
A. 图上最拉低「高级感」的 5–8 个具体地方（逐张图指出）；哪个是「廉价感」来源？
B. 给 5–8 条可落地升级（按投入产出排序）：比如层次/阴影/边框/圆角/间距节奏/字体字重/标题层级/强调色用量/空态/图标风格/动效。每条给出「改什么 → 改成什么 → 为什么」。
C. 深/浅两套各要单独说什么。
D. 只做 3 件事的话，做哪 3 件？
