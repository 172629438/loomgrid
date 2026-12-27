# UI 彻底重构 · 第 1 轮落地（2026-12-27）

设计依据：`notes/refactor/gpt-ui-redesign-2026-12-27.md`（GPT-6.3 Astra《LoomGrid Fluent Workspace 1.0》）
做法：小老板拍板「GPT 写完整代码，金轮审查 + 测试」。

## 已落地

| 批 | 内容 | commit |
|---|---|---|
| 批 7 | 设计系统：`lgui/theme.py` 新 Fluent 双主题色板（系统蓝 #0067B8 / #60B6FF，无黑金）+ 字阶 `fDisplay…fStatus` + 度量（controlHeight 32 / primaryHeight 36 / toolbarHeight 44…）+ compact + 旧 token 兼容；`pro/qml/LgBtn.qml` Fluent 重写；`pro/qml/DesignGallery.qml` 新建；Pro 默认主题 deep→light | `77833a1` |
| 批 8 | Pro 主窗重构（6 个 QML）：菜单(文件/视图/工具/帮助) → 工具条 → 输入文件 → **文件队列**（空态插画 + 拖放提示 + 列宽可拖 + 多选/键盘/右键）→ 快速模式 + 开始处理 → 处理日志（默认折叠）→ 状态栏；**品牌横幅 / 时段策略按钮 / 切换主题按钮全删** → 策略入口改到 工具菜单「充放时段策略管理...」，主题收到 视图→主题 | `5036a50` |
| 批 9 | Pro Max 主窗重构（3 个 QML）：五菜单 → 统一工具条 → **输出目录独立栏** → 左文件队列(65-70%) + 右任务/日志（分析引擎常驻）→ 快速模式+开始处理 → 状态栏；窄窗自适应（≤1040 / ≤900）；保留 Motion/Effects/animator/toast 接线与 allowClose → `Qt.exit(0)` | `e350d23` |

## 验收证据

- `lgui/theme.py`：无 `#E3B341` / `#1F6FB2`；`theme_map()` 默认 `light`；Pro 入口 `theme_map('light')` + `_theme_name = "light"`。
- Pro `pro/qml/Main.qml`：`时段策略` 只剩注释/日志文案（`工具→充放时段策略管理...` 在 MainMenuBar）；无品牌横幅（`LoomGrid` 只出现在窗口标题）。
- `pro/qml/DesignGallery.qml`：离屏加载 0 warning（`_tmp/ui_review/gallery_light.png` / `gallery_deep.png`）。
- `python -m pytest tests -q` → **1379 passed**（199 subtests）。
- `python tools/e2e_pro.py` → **9/9 PASS**；`python tools/e2e_promax.py` → **8/8 PASS**。
- `python tools/ui_review_shots.py pro` → 12 shots（深）/ `--theme light` → 12 shots（浅）；`promax` → 15 shots；均 0 error。
- 新主窗实拍：`build_release/ui_review/pro/pro_01_main_empty.png`（深）、`pro_light/pro_01_main_empty.png`（浅）、`promax/pro_max_01_main_empty.png`。
- 工具适配：`ui_review_shots.py` / `ui_button_sweep.py` 的策略管理器改走 `StrategyManager.openManager()`（主窗按钮已删）；主窗按钮白名单更新。测试适配：`test_professional_qml` 用 `theme_map` 打底、`test_lgbtn_size_tiers` 改锚新三档。

## 未做（下一轮）

- Pro Max 欢迎层（C9，`WorkbenchDialogs.qml` 的阻塞式欢迎）→ 设计要求：非阻塞首次引导 / 默认不再弹。
- 其余窗口仍用旧 token 兼容层 + 旧结构：MappingDialog / PreviewDialog / ExportConfirmDialog / ProfessionalWindow / 策略管理 / 各辅助窗（设计 C3–C8、C11–C15）。
- 视图中「界面密度 / 主题跟随系统」尚未接线（theme_map 已有 compact 参数）。
- `pro_max/qml/WorkbenchDialogs.qml`、`RunDialogs.qml` 等未重写。
