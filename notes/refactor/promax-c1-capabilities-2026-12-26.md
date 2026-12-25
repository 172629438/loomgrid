# Pro Max · C1 capabilities 6 位 False 判定与接线（2026-12-26）

`pro_max/bridge/preview.py::capabilities` 的 6 个位：vector / professional / strategy_manager / fusion / desensitize / fullRender。
判定原则：**仓库有实现就接（app_services / bridge 注册），没有的写清维持 False**。

| 位 | 判定 | 做法 | 证据 |
|---|---|---|---|
| fullRender | **接** | `pro_max/app_services.py` 增 `_ensure_render_worker()`（`RenderWorkerSpec(draw_module="pro_max.plot.ultra_plot", figsize=EXPORT_FIGSIZE, dpi=EXPORT_DPI)` → `render_worker._init_render_worker`）+ `_process_render(*args)` → `_process_render_in_subprocess`；`build_app_services(process_render=_process_render)` → `preview_services` 合成 `preview_render_full`（`ultra_render_adapter`） | smoke：`_process_render(0, 2×96 数组, …)` → `(0, png 128959 bytes)`；`test_full_render_is_ultra_adapter` |
| vector | **接** | `app_services._vector_renderer(plan, data, path, fmt)`：title（parse_title/default_title）+ 乘倍率 → `ultra_plot._plot_curves(..., output_format=fmt)`（svg/pdf）→ 注册 `vector=` | smoke：伪 plan 2×96 → `x.svg` 89438 bytes |
| professional | **接** | `PreviewBridge.__init__`：`self._services["preview_professional"] = self._invoke_professional` → `openProfessional("A")`（打开专业分析窗口；菜单里仍有 A/B/C） | capabilities.professional → callable True（PreviewChart「分析当前」/ PreviewStrategyPanel「专业模式」按钮解锁） |
| strategy_manager | **接** | `PreviewBridge.strategyManagerRequested` Signal + `_invoke_strategy_manager` service；`PreviewDialog.qml` `Connections.onStrategyManagerRequested → strategyManager.openManager()` | capabilities.strategyManager → True（PreviewStrategyPanel「管理策略」按钮解锁；与「充放电策略管理」按钮同窗口） |
| fusion | **维持 False** | `pro_max/analysis/curve_fusion.fuse_load_curves` 是分析层函数，签名不是 preview service 的 `{action, session, provider, token}`；QML 也没有消费 `capabilities.fusion` 的控件。不硬接。 | grep `capabilities\.fusion` 无命中 |
| desensitize | **维持 False** | 仓库无脱敏实现（`desensit` 只在 preview 桥的位名 / qml 按钮里出现） | grep 全仓无 `def .*desensit` |

## 测试
- `tests/test_app_services.py`：`test_registered_and_unregistered` 更新（`preview_render_full`、`preview_vector` 列入已注册；`preview_professional` 改为「由 PreviewBridge.__init__ 绑定，不在 build_app_services」注释）；新增 `test_full_render_is_ultra_adapter`。
- `python -m pytest tests -q` → **1270 passed**。

## 备注
- `preview_professional` / `preview_strategy_manager` 绑定在 PreviewBridge 实例上（`self._services` 是 `app._services` 同一个 dict），不在 `build_app_services()` 的返回里——所以 `build_app_services()` 的单元测试不把两者算进注册表。
- `_ensure_render_worker` 在预览队列线程里第一次调用时才初始化 `_SPEC`（原本只在进程池 initializer 里设）；`_init_render_worker` 内部 `limit_math_threads` / `_win_boost_process_performance` 在主进程调用无副作用（实测 import+init 0.75s 内完成）。
