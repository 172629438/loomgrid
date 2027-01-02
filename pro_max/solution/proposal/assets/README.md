# 一键方案母版（proposal master）

`1211_master.pptx` 是「一键方案 → 生成方案 PPTX」的默认母版（29 页，约 136 MB），
`pro_max/solution/proposal/pptx_writer.py::DEFAULT_TEMPLATE` 指向这里。

**为什么不入库**：单文件 136 MB 超过 GitHub 的 100 MB 文件上限（普通 git push 会被拒），
因此 `pro_max/solution/proposal/assets/*.pptx` 在 `.gitignore` 里排除，只在本地保留。
打包（`tools/pack_ui_exe.py pro_max`）会把本目录打进 `_internal/pro_max/solution/proposal/assets/`，
发行 zip 内含母版，终端用户无需另放。

**需要重新获取时**：向项目方要 `1211_master.pptx` 放到本目录。
SHA-256 `A7DC2D2E82700C2E35BDA6D4854963DE336EADC2CA5DA3FEB9AEA55BB86AC4A9`（约 136.1 MB 这一版）。
缺母版时源码版 / 冻结版「生成方案」会报「母版不存在: …1211_master.pptx」。
