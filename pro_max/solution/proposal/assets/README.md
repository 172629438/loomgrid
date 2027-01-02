# 一键方案母版（proposal master）

`1211_master.pptx` 是「一键方案 → 生成方案 PPTX」的默认母版（29 页，约 136 MB），
`pro_max/solution/proposal/pptx_writer.py::DEFAULT_TEMPLATE` 指向这里。

**Git LFS 管理**：单文件 136 MB 超 GitHub 普通 git 的 100 MB 上限，故走 Git LFS
（`.gitattributes`：`pro_max/solution/proposal/assets/*.pptx filter=lfs diff=lfs merge=lfs -text`）。
首次 clone 后执行 `git lfs pull`（或 `git lfs install` 后 checkout 自动 smudge）取出真实文件。
打包（`tools/pack_ui_exe.py pro_max`）会把本目录打进 `_internal/pro_max/solution/proposal/assets/`，
发行 zip 内含母版，终端用户无需另放。

**SHA-256**：`A7DC2D2E82700C2E35BDA6D4854963DE336EADC2CA5DA3FEB9AEA55BB86AC4A9`（约 136.1 MB 这一版）。
缺母版时源码版 / 冻结版「生成方案」会报「母版不存在: …1211_master.pptx」。
