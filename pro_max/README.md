# LoomGrid Pro Max（v0.1 骨架）

Ultra v3.2.10 的全功能线重构体。架构定稿见 `docs/adr/0003-pro-max-architecture.md`。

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

## 目录（v0.1：跟 Pro 同骨架，独立包，不 import pro）

| 路径 | 说明 |
|---|---|
| `pro_max/app.py` · `__main__.py` | 入口：QGuiApplication + QQmlApplicationEngine |
| `pro_max/contracts.py` | 数据契约（RunSpec / PreviewSettings / ExportDecision） |
| `pro_max/pipeline/stages.py` | 四阶段纯函数（auto_mapping / scan_all） |
| `pro_max/pipeline/runner.py` | QThread Runner（对应旧 ProcessingThread） |
| `pro_max/pipeline/workers.py` | 进程池绘图执行（对应旧 _execute_plot_tasks） |
| `pro_max/pipeline/headless.py` | 无 Qt 全流程（对拍用） |
| `pro_max/bridge/app.py` | AppBridge（QML 唯一入口） |
| `pro_max/imaging/` | 预览图（QQuickImageProvider + render_preview_png） |
| `pro_max/plot/ultra_plot.py` | **Ultra 的绘图栈**（_draw_curves_core / _plot_curves / _plot_single_worker + 36 个自由依赖，
  原样抽自 Ultra v3.2.10，由 `tools/extract_ultra_plot.py` 生成）· ⚠ 会诊 C7：这是**临时保真桥**
  （只为 A08 字节一致）——限期收敛：要么把 Ultra 的差异并入 `plotting/curves`（一个来源），要么在 A08 上登记差异后删桥 |
| `pro_max/qml/Main.qml` | 主窗 + 映射 / 预览 / 导出确认三个对话框 |
| `../lgui/` | 共用表现层 kit：主题 token（ADR-0002）+ ReplyChannel |

## v0.1 的边界（老实说）

- 已通：选文件 → 映射 → 扫描 → 预览（含预览图）→ 导出确认 → 生成 PNG → 报告（QML 对话框全走通，冒烟 done）。
- **对拍 48/48 全绿（Ultra 侧真跑它的 ProcessingThread）**：
  - A08/A10：搬了 Ultra 的绘图栈（`pro_max/plot/ultra_plot.py`）—— 图像字节与 Ultra 一致。
  - A01/A02（A1 长表示数）：搬了 Ultra 的 `_scan_long_chunk` + `_convert_accumulated_to_power`
    （`pro_max/plot/ultra_ingest.py`）并在 `pro_max/pipeline/ultra_provider.py` 把
    `services.provider._parse_long_to_standard` 换成 Ultra 版（签名适配，只影响 Pro Max 进程）。
  - 比较器 `_eq` 支持 NaN==NaN。
- 还没做：`pro_max/analysis/**`（EnergyStorageEngineer 13 步、MILP、Forecast、MPC、extensions …… 见 ADR-0003 §D2）。
- 预览图渲染（`pro_max/imaging/render.py`）仍用 `plotting.curves` 的 `_draw_curves_core`（还没换 ultra_plot 版）——
  ⚠ 会诊 C8：两处渲染源不一致，统一到同一个 `_draw_curves_core` 后再上屏。

## 对拍

```bash
python tools/parity_pro_max.py     # 12 锚点 × 4 场景（当前 48/48 全绿）
python tools/perf_pro_max.py       # 启动 / RSS 对比，3 次中位
```
