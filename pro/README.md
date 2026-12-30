# LoomGrid Pro（v0.8 Beta）

> 2026-12-30 现行主线。`pro/__init__.py` 的 `__version__` 为 `0.8.0-beta`，`pro/app.py` 的窗口版本为 `0.8 Beta`。
> Pro 是 Fusion v2.3.40 的 QML + Qt Quick 重构体，入口 `python -m pro`。`apps/负荷曲线批量生成工具 Pro 融合版 (v2.3).py` 与 `legacy/` 仅作历史、回滚与对拍参考，不是当前主线入口。
> 架构背景见 `docs/adr/0001-pro-architecture.md`（2026-12-24 设计稿）。**接手先读该文顶部的「2026-12-27 实施现状」**：其中状态表的多行“待建”已过时，当前文件与接线以现状说明和代码为准。

## 跑

```bash
python -m pro          # QML 主窗（要求 PySide6 6.11）
```

无头全流程（对拍 / 测试用）：

```python
from pro.contracts import RunSpec
from pro.pipeline.headless import run_headless

res = run_headless(RunSpec(files=[...], output_dir="out", mappings={...}))
```

## 目录（现状）

| 路径 | 说明 |
|---|---|
| `pro/app.py` · `pro/__main__.py` | 入口：`freeze_support()` → `QGuiApplication` + `QQmlApplicationEngine`；装配 `PreviewAppBridge`、`ProfessionalFlow`（→ `ProfessionalModeDialog` / `ProfessionalWindow`）、导出确认桥与主窗工具 |
| `pro/contracts.py` | 数据契约：`RunSpec` + 三个 dialog kind（预览/导出确认的答复是 dict，见 `bridge/app.py::_auto_reply`） |
| `pro/pipeline/stages.py` | 四阶段纯函数（auto_mapping / build_mappings / scan_all / default_preview_settings） |
| `pro/pipeline/runner.py` · `workers.py` · `cache.py` · `headless.py` | QThread Runner、进程池绘图、线程安全 raw-df 缓存、无 Qt 全流程 |
| `pro/bridge/app.py` · `preview_app.py` | `AppBridge` / `PreviewAppBridge`：状态机、文件、主题、预览、对话框路由 |
| `pro/bridge/file_input.py` · `mapping.py` · `preview.py` · `strategy.py` | 文件列表 / 列映射 / 预览树与设置 / 策略管理 |
| `pro/bridge/professional.py` · `professional_flow.py` · `professional_owner.py` | 专业分析桥与流程（A/B/C 模式、`ProfessionalWindow` 生命周期） |
| `pro/bridge/export_confirm.py` · `main_window.py` · `async_task.py` | 导出确认清单 / 主窗菜单与工具 / 异步任务 |
| `pro/qml/` | `Main.qml`，以及独立的 `MappingDialog.qml`、`PreviewDialog.qml`、`ExportConfirmDialog.qml`、`ProfessionalWindow.qml`、`ProfessionalModeDialog.qml`、`SimulationConfigDialog.qml`、`PVFeedbackDialog.qml`、`strategy/StrategyManager.qml`、`strategy/StrategyWindow.qml` 等 |
| `pro/model/` · `pro/imaging/` · `pro/jobs/` | 专业模型 / QQuickImageProvider 与预览渲染 / 专业绘图任务池 |
| `../core/` · `../services/` · `../plotting/` · `../algorithms/` · `../lgui/` | 两线共享：内核、配置/电价/容量/导出、绘图、算法包、主题 token + `ReplyChannel`。`pro/` 与 `pro_max/` 仍各自保留适配层副本，复制分叉尚未完全收敛 |

## 现状与边界（已核对）

- 已通：选文件 → 映射对话框 → 扫描/预加载 → 预览（含预览图）→ 导出确认 → 生成 PNG 与报告；对拍 `tools/parity_pro.py` 为 48/48 绿（2026-12-27 验收记录）。
- 专业分析入口已接：`pro/app.py` 创建 `ProfessionalFlow` 并绑定到 `NativePreviewServices`；主窗/预览经 `ProfessionalModeDialog.qml` 选择模式后打开 `ProfessionalWindow.qml`。策略管理由 `pro/bridge/strategy.py` + `pro/qml/strategy/` 承接。
- 主题持久化：`services.config` 的 `ui_theme`（`system` / `light` / `deep`，默认 `system`）由 `AppBridge` 读写；启动时 `theme_map(bridge.themeName)` 使用保存的偏好（选 `system` 时跟随系统），`setTheme` / `followSystemTheme` 把选择写回同一配置键。
- ADR-0001 的状态表是 2026-12-24 历史设计：其中多个“待建”桥现已落地；实际文件名与设计名的对应见 ADR 顶部「实施现状」。
- 当前共享范围只到 `core/`、`services/`、`plotting/`、`algorithms/`、`lgui/`（主题 token、`ReplyChannel`、e2e hook）；QML 组件由两条线各自维护，未建统一的 22 组件库。

## 对拍与实测

```bash
python tools/parity_pro.py    # 12 锚点 × 4 场景，当前 48/48 ALL GREEN
python tools/perf_pro.py      # 启动 / RSS 对比，3 次中位
```
