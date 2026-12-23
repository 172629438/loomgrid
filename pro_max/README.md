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
| `pro_max/qml/Main.qml` | 主窗 + 映射 / 预览 / 导出确认三个对话框 |
| `../lgui/` | 共用表现层 kit：主题 token（ADR-0002）+ ReplyChannel |

## v0.1 的边界（老实说）

- 已通：选文件 → 映射 → 扫描 → 预览（含预览图）→ 导出确认 → 生成 PNG → 报告（QML 对话框全走通，冒烟 done）。
- **对拍 38/48（Ultra 侧真跑它的 ProcessingThread）**：
  - 12 锚点里 A03–A07、A09、A11、A12 全过；A01/A02 在 W1/L1/T1 过、A1（长表示数）差 1（见下）。
  - **A08/A10（PNG 哈希 / 大小）0/4**：Ultra 的绘图栈是它自己的 `_draw_curves_core` / `_plot_curves` /
    `_plot_single_worker`（带 fit_overlay、DesignTokens 暗色、LineCollection 批量等），与 `plotting/curves.py`
    不同 → 图字节不一样。要过就得把 Ultra 的绘图栈搬进 `pro_max/`（下一步）。
  - **A1 长表示数**：Ultra 的 `_convert_accumulated_to_power` 给出 96 点、首点 −1520；core 给 95 点（丢首点）。
    这是 Ultra 自己的口径（UI 上走不到这条路径）——要对齐也得把 Ultra 的 ingest 分支搬来。
- 还没做：`pro_max/analysis/**`（EnergyStorageEngineer 13 步、MILP、Forecast、MPC、extensions …… 见 ADR-0003 §D2）。

## 对拍

```bash
python tools/parity_pro_max.py     # 12 锚点 × 4 场景（当前 38/48）
```
