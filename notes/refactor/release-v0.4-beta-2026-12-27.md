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
| zip | LoomGrid-Pro-v0.4-beta-win64.zip 258.2 MB · 4036 文件 | LoomGrid-ProMax-v0.4-beta-win64.zip 258.3 MB · 4057 文件 |
| SHA-256 | `dda9aa2cff2a4584c6f6e99bab329e119262eac927c3bba0874242594f61403a` | `0f70b20ec3ea7f259177a4a97c53dee55adbaa0f6a53e886ab01f48c27d9f7ac` |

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

## 3. 回归

- pytest **1409 passed**（199 subtests）
- e2e_pro 9/9、e2e_promax 8/8（warnings 0）、user_walkthrough PASS、parity 双绿
- acceptance 证据包：`notes/refactor/acceptance-bundle-2026-12-27.md`

## 4. GitHub Release（prerelease）

| tag | 标题 | 资产 | digit |
|---|---|---|---|
| `pro-v0.4-beta` | LoomGrid Pro v0.4 Beta — UI 彻底重构（Fluent Workspace） | LoomGrid-Pro-v0.4-beta-win64.zip 270774906 | sha256 与本地一致 ✓ |
| `pro-max-v0.4-beta` | LoomGrid Pro Max v0.4 Beta — UI 彻底重构（Fluent Workspace） | LoomGrid-ProMax-v0.4-beta-win64.zip 270874127 | sha256 与本地一致 ✓ |

- 正文用 `tools/release_hints.py` 的 `compose_pro()` 拼装：顶部 `<!-- dl-hint -->` 下载指引 + 末尾 `<!-- ver-guide -->` 版本指引（新增 `PROD_PRO` / `PROD_PROMAX` / `version_guide_pro()` / `compose_pro()`）。
- 旧版版本指引一并刷新：`pro-v0.1..v0.3-beta` 与 `pro-max-v0.1..v0.3-beta` 六个 Release 的「该用哪个版本」改为指向 v0.4（如实标注「这是历史版本」）。
- 回读核验：两份 Release `isDraft=false`、`isPrerelease=true`、正文含两段标记各 1、资产 digest 与本地 SHA-256 一致。

## 5. 说明

- README / docs/index.html 的版本引用已从 v0.3 全量换到 v0.4（版本行、下载链接、badge、版本表、截图注脚、FAQ 标题等）；日期行改为 2026-12-27。
- 未改的：`docs/adr/0001-pro-architecture.md`（历史 ADR，写的是 v0.3 当时实况）、`pro/README.md`（v0.3 骨架文档）。
