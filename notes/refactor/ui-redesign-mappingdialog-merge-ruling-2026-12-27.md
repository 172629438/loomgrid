# MappingDialog 等「两份实现」共享化裁定（2026-12-27，第 8 轮）

第 5 轮记录的「仍未做」里有一条：Pro 与 Pro Max 各一套 MappingDialog 等，未合并为共享组件。
本轮评估后的结论：**现在不合并**，给出判据与后续中间步。

## 一、事实（2026-12-27 实测）

| 文件 | Pro 行数 | Pro Max 行数 | 同 MD5？ |
|---|---:|---:|---|
| MappingDialog.qml | 3869 | 3082 | 否 |
| ExportConfirmDialog.qml | 3737 | 1921 | 否 |
| PreviewDialog.qml | 4575 | 2193 | 否 |
| ProfessionalWindow.qml | 2264 | 6066 | 否 |
| ProfessionalTable.qml | 178 | 263 | 否 |

没有「复制粘贴没改」的重复文件：每一份都已分叉。

## 二、为什么不合并

1. **数据契约不同**：同一个名字的窗体背后挂的 bridge 不同（Pro 的 `app` = PreviewAppBridge 家族，Pro Max 的是 AppBridge + WorkbenchDialogs/RunDialogs/MappingSampleDialog 等），
   状态机的状态名、回调结构、payload 字段都不一样（两边各自服务于不同的 pipeline）。
2. **没有等价性回归网**：两份窗体各 2000–4500 行，e2e 只覆盖主流程场景（9/9 与 8/8），没有逐控件行为快照；硬合并一旦有偏差，现有测试抓不住。
3. **成本 ≫ 收益**：合并意味着写一个 3500 行级别的通用 Mapping 组件 + 两套适配层 + 两套 e2e/截图/单测重打；
   而 UI 重构（第 1–7 轮）已经把两份窗体各自按同一份设计规范（C3/C11）改成一致外观——两者的外观差异已经很小。
4. **风险面更大**：当前主流程全绿（pytest 1397、e2e 9/9+8/8），为「结构洁癖」冒一次高风险重构不划算。

## 三、已经共享的部分（不是完全重复）

- 底层逻辑已经共享：`core.ingest` / `core.timegrid` / `core.spaces` 两程序都 import（见 pro/pipeline/*、pro_max/pipeline/*、pro_max/analysis/data_ingest.py 等）。
- 差别在 QML 窗体层（布局、交互状态、bridge 绑定），不在算法层。

## 四、将来若要做：先满足这三条判据

1. 有「对照测试」：同一份样例数据、同一组交互序列，两程序产出等价（可自动化比对）。
2. 先抽逻辑层（纯函数/QML 组件）再合窗体：第一步只能是把两边都用的纯逻辑函数搬到 `core` 并加共享单测，不碰 QML。
3. 要有回滚方案：一次只合一个窗体（先 MappingDialog），合并后两程序 e2e 全过才继续下一个。

## 五、本轮实际动作

- 不改代码；把本条从「仍未做」改成「已裁定：不合并（有判据）」。
- 相应记录写进 `notes/refactor/ui-redesign-round8-2026-12-27.md`。
