# LoomGrid Pro / Pro Max v0.4 Beta 发布记录 — 2026-12-27

> 版本号：`0.4.0-beta`（`pro/__init__.py` / `pro_max/__init__.py`）；`app.py` 的 `version='0.4 Beta'`；CHANGELOG 顶部条目；tag `pro-v0.4-beta` / `pro-max-v0.4-beta`。
> 代码提交：`15a6826` feat(release): v0.4 Beta — UI 彻底重构（Fluent Workspace）+ 密度/主题/来源小尾巴 + 版本号 v0.4 Beta

## 1. 打包

`python tools/pack_ui_exe.py pro` / `pro_max`（PyInstaller 6.20 onedir windowed）

| 项 | Pro | Pro Max |
|---|---:|---:|
| exe | LoomGrid-Pro.exe 31.3 MB | LoomGrid-ProMax.exe 31.3 MB |
| dist 文件数 / 体积 | 4034 / 607.4 MB | 4056 / 607.8 MB |
| qml / icon / e2e 脚本 / PySide6 | 均 ✓ | 均 ✓ |
| zip | LoomGrid-Pro-v0.4-beta-win64.zip 258.2 MB · 4034 文件 | LoomGrid-ProMax-v0.4-beta-win64.zip 258.3 MB · 4056 文件 |
| SHA-256 | `18ec8248b0a62e2d4744ee8b98035299ef930558874bd78bcfa03c39c4e38c4e` | `7606df1ae3156ed39bea0f6493f2c19ebbe165d6983f4b440e3662c9429100e9` |

zip 内顶层目录：`LoomGrid-Pro\` / `LoomGrid-ProMax\`（与 exe 同名，解压双击即用）。

## 2. 冻结包深度测试（`python tools/exe_deep_test.py --with-e2e`）

| 项 | Pro | Pro Max |
|---|---:|---:|
| 启动到窗口（cwd=临时目录） | 2.68 s | 2.95 s |
| 窗口标题 | `LoomGrid Pro — 负荷曲线批量生成` | `LoomGrid Pro Max — 未命名项目` |
| 10s 后存活 / WorkingSet | True / 256.2 MB | True / 314.9 MB |
| WM_CLOSE 退出 | closed=True，退出码 0 | closed=True，退出码 0 |
| 冻结包 e2e（exe --e2e-pro / --e2e-promax） | **9/9**（38.7 s，rc=0） | **8/8**（40.6 s，rc=0） |

冻结包 e2e 是真 exe 跑的（`lgui/e2e_hook.py` → `_internal/tools/e2e_*.py`），含 QTest 真鼠标点、PNG/HTML 产物检查。

> 上表是首次实测；去运行时产物重打 zip 后又跑了一次（`build_release/exe_deep_test_v04_rerun.json.log`）：Pro 2.28 s / 274.1 MB / e2e 9/9（39.4 s）；Pro Max 2.28 s / 313.1 MB / e2e 8/8（41.2 s）；两边 WM_CLOSE 退出码 0。以复测为准，§2 表数字仅作首测留档。

## 3. 回归

- pytest **1410 passed**（199 subtests；1409 + 版本一致性测试 1 条）
- e2e_pro 9/9、e2e_promax 8/8（warnings 0）、user_walkthrough PASS、parity 双绿
- acceptance 证据包：`notes/refactor/acceptance-bundle-2026-12-27.md`

## 4. GitHub Release（prerelease）

| tag | 标题 | 资产 | digit |
|---|---|---|---|
| `pro-v0.4-beta` | LoomGrid Pro v0.4 Beta — UI 彻底重构（Fluent Workspace） | LoomGrid-Pro-v0.4-beta-win64.zip 270772418 | sha256 与本地一致 ✓ |
| `pro-max-v0.4-beta` | LoomGrid Pro Max v0.4 Beta — UI 彻底重构（Fluent Workspace） | LoomGrid-ProMax-v0.4-beta-win64.zip 270872167 | sha256 与本地一致 ✓ |

- 正文用 `tools/release_hints.py` 的 `compose_pro()` 拼装：顶部 `<!-- dl-hint -->` 下载指引 + 末尾 `<!-- ver-guide -->` 版本指引（新增 `PROD_PRO` / `PROD_PROMAX` / `version_guide_pro()` / `compose_pro()`）。
- 旧版版本指引一并刷新：`pro-v0.1..v0.3-beta` 与 `pro-max-v0.1..v0.3-beta` 六个 Release 的「该用哪个版本」改为指向 v0.4（如实标注「这是历史版本」）。
- 回读核验：两份 Release `isDraft=false`、`isPrerelease=true`、正文含两段标记各 1、资产 digest 与本地 SHA-256 一致。

## 5. 说明

- README / docs/index.html 的版本引用已从 v0.3 全量换到 v0.4（版本行、下载链接、badge、版本表、截图注脚、FAQ 标题等）；日期行改为 2026-12-27。
- 未改的：`docs/adr/0001-pro-architecture.md`（历史 ADR，写的是 v0.3 当时实况）、`pro/README.md`（v0.3 骨架文档）。

## 6. 复核跟进（独立只读复核后的修正）

- **zip 清理重打**：首次 zip 把运行时产物带进了包（Pro 的 `column_mapping_config.json`、两程序 `_internal/build_release/e2e_*_report.json`）。删掉后重打：
  Pro 4034 文件、ProMax 4056 文件；SHA-256 更新为 `18ec8248…` / `7606df1a…`（本文件表格已改）；GitHub Release 资产已删旧传新、正文 SHA 同步 PATCH；gh 回读快照重取（`build_release/_relv04_*_new.json`：digest/size/正文 SHA 均为新值）。
- **README 链接错**：`README.md:223`「上一个 Beta」被全局替换误改成指向 v0.4 自身 → 改回 v0.3-beta 链接。
- **docs 遗留**：`docs/旧版界面与动效设计.md:4` 的「v0.3 Beta 的界面实拍…」→ v0.4 Beta。
- **本地 tag**：`git fetch --tags` 后本地已有 `pro-v0.4-beta` / `pro-max-v0.4-beta`。
- **release_hints force 路径**：`fix_existing(force=True)` 原来一律用 Fusion/Ultra 的 `version_guide()` → 新增 `_guide_for(tag)`（pro- / pro-max- 前缀走 `version_guide_pro()`）与 `_is_current()`；旧的六个 pro Release 指引刷新用的是一次性脚本（`build_release/_refresh_old_guides.py`，未入库），与此不冲突。
- **版本号一致性测试**：新增 `tests/test_release_version_consistency.py` 1 条（`__version__` 推显示串 == app.py 字面；CHANGELOG 顶部、README 头部同版）。
- **验收快照更新**：在发版提交上重跑 acceptance（见下）。
- acceptance 刷新：23:05:46 @ 9ccb6d6，全 rc=0，pytest **1410 passed**（含新增版本一致性测试 1 条），`notes/refactor/acceptance-latest-2026-12-27.json` 已同步。
- **重打后复测**：清掉运行时产物重打 zip 之后，再跑一次 `python tools/exe_deep_test.py --with-e2e`（exe 字节未变，只为把证据链补回）：结果见 `build_release/exe_deep_test_v04_rerun.json.log`。
- **线上正文数字**：两份 Release 正文的「pytest 1409 passed」已 PATCH 为 1410（与 CHANGELOG / 本记录一致）；旧的 gh 回读快照三份已删，只留 `_new` 两份。
