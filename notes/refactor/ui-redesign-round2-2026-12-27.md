# UI 彻底重构 · 第 2 轮落地（2026-12-27）

延续第 1 轮（设计系统 + 两个主窗）。本轮把「主流程的两个共用窗口」与欢迎层换上 Fluent 外壳。

| 批 | 内容 | commit |
|---|---|---|
| 批 10 | **Pro 配置字段映射** `pro/qml/MappingDialog.qml` 重写（1479→3873 行）：1-2-3-4 阶段条 + 左侧数据格式/字段映射/负荷列 + 右侧 97 列字段核对表；设计 C3 | `e80227b` |
| 批 10b | **Pro 生成确认清单** `pro/qml/ExportConfirmDialog.qml` 重写（1743→3752 行）：阶段条 + 确认摘要 + 输出目录 + 批量工具条 + 输出表格；设计 C6 | `6afcbeb` |
| 批 11 | **Pro Max 配置字段映射** `pro_max/qml/MappingDialog.qml` 重写（766→3086 行）：左侧映射 + 右侧逐列单选/勾选表 + 校验结果；设计 C11 | `3864899` |
| 批 11b | **Pro Max 生成确认清单** `pro_max/qml/ExportConfirmDialog.qml` 重写（717→1925 行）；设计 C14 | `645e007` |
| 批 12 | **Pro Max 欢迎层 C9**：`WorkbenchDialogs.qml` 的 welcomeDlg 从 Modal 改成窗口内 Popup（非阻塞、520 宽、三条步骤、查看手册/关闭引导、「下次启动时显示欢迎页」默认不勾） | `923cf92` |

## 验收证据

- `python -m pytest tests -q` → **1379 passed**
- `python tools/e2e_pro.py` → **9/9 PASS**；`python tools/e2e_promax.py` → **8/8 PASS**
- `python tools/user_walkthrough.py` → **PASS**（dialog_audit rc=0, report ok=True）
- `python tools/ui_review_shots.py pro --theme light` → 12/12；`promax --theme light` → 15/15（0 error）
  （复核捉到深色 `ui_review/pro`、`promax` 还是旧图 → 补拍深色：pro 12/12、promax 15/15）
  - 新图：`pro_light/pro_02_mapping.png`、`pro_light/pro_05_export_confirm.png`、
    `promax_light/pro_max_02_mapping.png`、`promax_light/pro_max_06_export_confirm.png`、`promax_light/pro_max_00_welcome.png`
- 审校时修掉：GPT 在 promax ExportConfirm 里加的 `▾` 缺字形（改「更多」「选择」）；`ui_review_shots_promax.py` 欢迎页定位改按文本找 Popup。
- 保留硬约束：Pro 的 `onClosing` 隐藏放行守卫（关窗驻留修复）仍在；api/controller 接口与按钮文案未改。

## 未做（下一轮）

- PreviewDialog / ProfessionalWindow / 策略管理 / 各辅助窗（C4/C5/C7/C8/C12/C13/C15）
- 界面密度 / 主题跟随系统 接线
- 老版（Fusion/Ultra）逐项对照表
