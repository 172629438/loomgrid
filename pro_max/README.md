# LoomGrid Pro Max（v0.9 Beta）

> 2026-12-30 现行主线。`pro_max/__init__.py` 的 `__version__` 为 `0.9.0-beta`，`pro_max/app.py` 的窗口版本为 `0.9 Beta`。
> Pro Max 是 Ultra v3.2.10 的 QML + Qt Quick 重构体，入口 `python -m pro_max`。`apps/负荷曲线批量生成Ultra.py` 与 `legacy/` 仅作历史、回滚与对拍参考。
> 架构背景见 `docs/adr/0003-pro-max-architecture.md`（2026-12-24 设计稿）。**§D2 的 18 文件表是设计稿，不是现状**；接手先读该文顶部的「2026-12-27 实施现状」。

## 跑

```bash
python -m pro_max      # QML 主窗（要求 PySide6 6.11）
```

无头全流程（对拍 / 测试用）：

```python
from pro_max.contracts import RunSpec
from pro_max.pipeline.headless import run_headless

res = run_headless(RunSpec(files=[...], output_dir="out", mappings={...}))
```

## 目录（现状）

| 路径 | 说明 |
|---|---|
| `pro_max/app.py` · `__main__.py` | 入口：`freeze_support()` → `QGuiApplication` + `QQmlApplicationEngine`；创建共享 `services.config.Config`，经 `build_app_services(config_manager=...)` 装配 `AppBridge`，再接策略桥、`PreviewBridge`、`ProfessionalBridge` |
| `pro_max/contracts.py` | 数据契约：`RunSpec` + 三个 dialog kind（预览/导出确认的答复是 dict，见 `bridge/app.py::_auto_reply`） |
| `pro_max/pipeline/` | `stages.py` / `runner.py` / `workers.py` / `headless.py` / `cache.py` / `ultra_provider.py` / `ultra_scan.py` |
| `pro_max/bridge/` | `app.py`（`AppBridge`）、`preview.py`（`PreviewBridge`，含专业分析入口）、`professional.py`（`ProfessionalBridge`）、`strategy_bridge.py`、`run_dialogs.py`、`auxiliary.py`、`analysis_bridge.py`、`professional_link.py` |
| `pro_max/professional/` | 专业分析适配层，共 11 个 `.py`（含 `__init__.py`）：`model.py`、`services.py`、`adapters.py`、`actions.py`、`actions_extended.py`、`economics.py`、`exports.py`、`presentation.py`、`simulation_apply.py`、`wiring.py` 等；`wiring.py::build_professional_services()` 是生产装配入口 |
| `pro_max/analysis/` | **45 个 `.py`**（含 `__init__.py`、`_shared.py`、`_source.py`）纯 Python 分析层，不依赖 Qt、不 import `pro`：`engineer.py`、`finance.py`、`dispatch.py`、`demand.py`、`optimizer.py`、`forecast.py`、`mpc.py`、`settlement.py`、`extensions.py`、`risk.py`、`report.py`、`capacity.py`、`pv*.py`、`loadsim*.py`、`tariff*.py`、`ultra_legacy.py` 等；完整清单见 ADR-0003 顶部 |
| `pro_max/qml/` | `Main.qml`、预览家族（`PreviewDialog.qml`、`PreviewChart.qml`、`PreviewCurvePanel.qml`、`PreviewDataPanel.qml`、`PreviewOutputPanel.qml`、`PreviewStrategyPanel.qml`、`PreviewPopups.qml`）、`ProfessionalWindow.qml`、`ProfessionalTable.qml`、`MappingDialog.qml`、`ExportConfirmDialog.qml`、`WorkbenchDialogs.qml`、`RunPanelWindow.qml`、`strategy/` 等 |
| `pro_max/plot/ultra_plot.py` · `ultra_ingest.py` | 从 Ultra v3.2.10 抽出的 **Pro Max 唯一渲染源**（`tools/extract_ultra_plot.py` 生成）：导出/预览/矢量全部走它；`ultra_ingest.py` + `pipeline/ultra_provider.py` 承接 A01/A02 长表示数口径 |
| `pro_max/imaging/` | QQuickImageProvider + 预览渲染；`render.py` 当前仍走 `plotting.curves._draw_curves_core`，与导出侧 `ultra_plot` 仍是两处渲染源 |
| `pro_max/model/preview_model.py` · `preview_services.py` · `preview_jobs.py` · `ui_logic.py` · `dialog_models.py` · `dialog_sessions.py` | 预览模型/服务/任务、工作台逻辑与对话框模型（原在包根，2026-12-30 归入 `model/`） |
| `../core/` · `../services/` · `../plotting/` · `../algorithms/` · `../lgui/` · `../qml_kit/` | 两线共享；Pro Max 不 import `pro`（并行度策略走 `services.batch_policy`，QML 共享组件走 `qml_kit/`）；`bridge/`、`pipeline/`、`model/` 仍与 Pro 同构分叉 |

## 现状与边界（已核对）

- 已通：入口 → 选文件 → 映射 → 扫描 → 预览（`PreviewBridge` + 预览家族 QML）→ 导出确认 → PNG/报告；专业分析已接 `ProfessionalBridge` → `ProfessionalWindow.qml`，生产服务由 `professional/wiring.py` 装配（`diagnostic_summary`、`economic_summary`、`demand_summary`、`pv` 与 `extra_actions*` 等）。
- 长表解析改为**按实例注入**：`pro_max/pipeline/ultra_provider.py` 不再修改 `services.provider._parse_long_to_standard` 全局；`get_parser()` 返回 Ultra 口径解析器，`install()` 只是兼容旧调用的空操作。`pro_max/pipeline/runner.py`、`headless.py`、`pro_max/app_services._scan_health` 构造 `DataProvider` 时传 `long_parser=get_parser()`；`tools/parity_pro_max.py` 的 Pro Max 侧也按实例注入。`DataProvider.__init__(enc='auto', long_parser=None)` 默认仍走 `core.ingest` 口径，因此同进程里 Pro/Fusion 与 Pro Max 不再互相污染解析口径。
- 共享 Config（2026-12-27 核对）：入口把同一个 `services.config.Config` 实例传给 `build_app_services`、策略桥和预览/专业上下文；`provinces` / `price_periods` 从该 Config 读取，策略保存/改名/删除/换省后 `PreviewBridge` 通过 `StrategyBinding` 刷新预览。**边界**：电价查询统一经 `analysis/tariff.py` 的 live canonical 接口（省名先规范化，策略桥与专业服务共享 live 库）；预览侧策略时段仍由 Config 提供，两套配置来源的差异需继续观察。
- 输入格式：`pro_max/model/ui_logic.py::SUPPORTED_SUFFIXES` 与 `Main.qml` 文件过滤器包含 `.xlsm` / `.xlsb`；底层 `core/ingest.py` 按扩展名选引擎（`.xlsb` → `pyxlsb`）。
- 健康评分：`pro_max/app_services.py::_scan_health` 已注册为服务 `health`，`AppBridge.scanHealth` 返回 `grade/score/detail/warnings`，`capabilities.health` 为真。
- 批处理：未注册 `batch` 服务，`capabilities.batch` 为假；QML 入口按该能力位禁用/隐藏，不再显示为可用。
- 对拍：`tools/parity_pro_max.py` 当前是 A01–A12 × 4 场景，48/48 ALL GREEN（2026-12-27 验收记录；`tools/parity_pro.py` 同样 48/48）；ADR-0003 §D7 的 B01–B10 设计锚点尚未进该脚本。
- 渲染单一来源（2026-12-30）：Pro Max 的导出、预览缩略图（`imaging/render.py`）、完整预览（`render_worker`）与矢量导出统一走 `pro_max/plot/ultra_plot.py::_draw_curves_core`；预览与导出不再分两套渲染。
- 仍保留的收敛点：`pro_max/analysis/` 的 43 个文件与 ADR-0003 §D2 的 18 文件设计稿不是一一对应。
- 2026-12-30 架构收敛：共享 QML 组件收敛到 `qml_kit/`（单一真源）；并行度策略迁到 `services/batch_policy.py`（Pro Max 不再 import `pro`）；预览缓存上限统一取 `PreviewImageProvider.CAPACITY`（旧 `max_cache=100` 会缓存已被淘汰的 URL → 空白图，Pro Max 此处已对齐 Pro）。

## 对拍

```bash
python tools/parity_pro_max.py     # 12 锚点 × 4 场景（当前 48/48 ALL GREEN）
python tools/perf_pro_max.py       # 启动 / RSS 对比，3 次中位
```
