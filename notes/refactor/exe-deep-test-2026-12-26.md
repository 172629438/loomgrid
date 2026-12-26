# exe 深度测试（Pro / Pro Max 冻结包）— 2026-12-26

> 打包：`python tools/pack_ui_exe.py pro` / `pro_max`（PyInstaller 6.20 onedir windowed）
> 测试：`python tools/exe_deep_test.py --with-e2e`
> 冻结包 e2e 机读报告：`notes/refactor/exe-e2e-pro-report-2026-12-26.json`（9）、`exe-e2e-promax-report-2026-12-26.json`（8）

## 一、产物结构

| 项 | Pro | Pro Max |
|---|---:|---:|
| exe | LoomGrid-Pro.exe | LoomGrid-ProMax.exe |
| exe 体积 | 31.3 MB | 31.3 MB |
| dist 文件数 / 体积 | 4035 / 607.0 MB | 4057 / 607.2 MB |
| `_internal/<app>/qml/Main.qml` | ✓ | ✓ |
| `_internal/<app>/resources/icon.ico` | ✓ | ✓ |
| e2e 数据（tools/e2e_pro.py、tools/e2e_promax.py、tests/_e2e_fixtures.py） | ✓ | ✓ |
| PySide6 目录 | ✓ | ✓ |

## 二、真启动（cwd = 临时目录，验 cwd 无关）

| 项 | Pro | Pro Max |
|---|---:|---:|
| 启动到窗口出现 | 1.77 s | 1.52 s |
| 窗口标题 | `LoomGrid Pro` | `LoomGrid Pro Max v0.3 Beta · 负荷曲线批量生成工具` |
| 10 s 后仍存活 | ✓ | ✓ |
| WorkingSet | 258.7 MB | 275.5 MB |
| WM_CLOSE → 退出码 | 0 | 0 |

## 三、冻结包端到端（exe --e2e-pro / --e2e-promax）

| 套件 | 场景 | 通过 | 耗时 | rc |
|---|---:|---:|---:|---:|
| Pro | 9（normal / resume / quick / cancel / batch / badfile / badonly / retry / retryfail） | **9/9** | 33.8 s | 0 |
| Pro Max | 8（normal / quick / cancel / batch / badfile / badonly / retry / deny） | **8/8** | 32.9 s | 0 |

链路与源码态 e2e 相同：addFiles → mapping → scan → preload → preview → confirm → generating → done，
含 QTest 真鼠标点（「生成图表」/「确定生成」等）、产物 PNG/HTML 检查（详见报告 JSON 的 outputs/errors）。
这是包里的真 exe 跑的（`lgui/e2e_hook.py`：`--e2e-pro` / `--e2e-promax` → `_internal/tools/e2e_*.py`），不是源码 import。

## 四、这轮测试抓出来的三个产物侧问题（都已修）

1. **pro app.main 没调 `multiprocessing.freeze_support()`**（pro_max 调了但在 e2e 分派之后）。
   冻结包里生成阶段的 `ProcessPoolExecutor`（spawn）worker 会重跑入口 → 又进 main → 死循环挂住（实测 4 进程卡死）。
   → 两个 app.main 都把 `freeze_support()` 提到最前（PyInstaller 的 rth 钩子接住 `--multiprocessing-fork` 并 exit）。
2. **windowed exe 的 `sys.stdout` 是 gbk 编码** → e2e `print('▶ …')` 直接 `UnicodeEncodeError`，弹
   「Unhandled exception in script」。→ `lgui/e2e_hook._ensure_streams()` 把 stdout/stderr `reconfigure(encoding='utf-8')`。
3. **`PySide6.QtTest` 没进包** → 冻结包 e2e 的 QTest 真点击报 `ModuleNotFoundError`，退回 fallback（首轮 9 个场景只过 2 个）。
   → `pack_ui_exe.py` HIDDEN 加 `PySide6.QtTest`（Pro Max e2e 直接 import QTest，没包到就报错弹窗挂住）。

修完重打，第二节 / 第三节是最终结果。

## 五、复跑

```
python tools/pack_ui_exe.py pro
python tools/pack_ui_exe.py pro_max
python tools/exe_deep_test.py --with-e2e
```
