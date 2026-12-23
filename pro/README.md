# LoomGrid Pro（v0.2 骨架）

Fusion v2.3.40 的重构体。架构定稿见 `docs/adr/0001-pro-architecture.md`。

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

## 目录

| 路径 | 说明 |
|---|---|
| `pro/app.py` · `pro/__main__.py` | 入口：QGuiApplication + QQmlApplicationEngine |
| `pro/contracts.py` | 数据契约（RunSpec / PreviewSettings / ExportDecision） |
| `pro/pipeline/stages.py` | 四阶段纯函数（auto_mapping / scan_all） |
| `pro/pipeline/runner.py` | QThread Runner（对应旧 ProcessingThread） |
| `pro/pipeline/workers.py` | 进程池绘图执行（对应旧 _execute_plot_tasks） |
| `pro/pipeline/headless.py` | 无 Qt 全流程（对拍用） |
| `pro/pipeline/cache.py` | 线程安全 raw-df 缓存 |
| `pro/bridge/app.py` | AppBridge（QML 唯一入口） |
| `pro/qml/Main.qml` | 主窗：文件列表 / 状态 / 日志 / 开始 / 取消 |
| `../lgui/` | 共用表现层 kit：主题 token（ADR-0002）+ ReplyChannel |

## v0.2 的边界（老实说）

- 已通：选文件 → 智能映射 → 扫描 → 预加载 → **预览对话框（QML，选分组/倍率/显示选项）** →
  生成 PNG → 生成报告（可对拍 48/48 绿）。
- 还没有：映射对话框（手工改列）、预览图像（现在预览框只有参数，没有缩略图）、
  导出确认清单、专业分析窗口、时段/策略编辑器。
- 导出确认目前仍由桥「自动按默认值答复」。

## 对拍与实测

```bash
python tools/parity_pro.py    # 12 锚点 × 4 场景，全绿退出 0
python tools/perf_pro.py      # 启动 / RSS 对比，3 次中位
```
