# 补审 11–14 摘要（UI 层 / bridge / pipeline）· 2026-12-24 深夜

GPT-6.3 Astra，六批并发，原始回复：`gpt-review-11.md` / `-12a.md` / `-12b.md` / `-13a.md` / `-13b.md` / `-14.md`
共 **44 个模块**（未审的最后一块）：36❌ / 5⚠ / 3✅。
（与 05–10 批同一口径：GPT 的 ❌ 偏激进，须逐条复查后才算数。）

| 批次 | 范围 | 模块数 | ❌ | ⚠ | ✅ |
|---|---|---:|---:|---:|---:|
| 11 | pro_max UI 状态层（preview_model / ui_logic / dialog_models / dialog_sessions / preview_jobs） | 5 | 5 | 0 | 0 |
| 12a | pro bridge（app / services / mapping / file_input / export_confirm / main_window） | 9 | 7 | 1 | 1 |
| 12b | pro bridge（preview / professional / strategy） | 6 | 5 | 1 | 0 |
| 13a | pro_max bridge（app / auxiliary / preview_scheduler / analysis_bridge / strategy_bridge） | 5 | 3 | 2 | 0 |
| 13b | pro_max bridge（preview / professional / professional_link / run_dialogs） | 4 | 4 | 0 | 0 |
| 14 | pro + pro_max pipeline（runner / stages / workers / headless / quick_mode / cache…） | 15 | 12 | 1 | 2 |

## 各批 Top 5（GPT 原话摘要）

**11（UI 状态层）**：① 统一容量/倍率/分组配置有效值解析与持久化；② 重构清洗、重采样数据依赖链 + 异步结果版本校验；③ 修 MappingSession 字段映射读取事务与提交校验；④ 修 SimulationConfigModel 年份状态机与 PV 匹配键类型；⑤ 统一逐组生成清单/路径冲突检查/原子导出。

**12a（pro bridge 前半）**：① 统一 Runner 批次生命周期、应答通道、取消及终态收口；② 统一 Config 注入、修正导入后运行时配置同步；③ 统一自动/人工预览与导出确认数据契约、统一两套 PreviewServices 接口；④ 修 MappingBridge 页面状态隔离/失败回滚/历史配置校验；⑤ 修文件扫描信号重入、单文件异常隔离及异步取消。

**12b（pro bridge 后半）**：① 打通预览与专业窗口设置同步链路；② 统一预览会话状态机及异步退出协议；③ 修专业出图任务启动/取消/重试状态机；④ 统一专业分析重算入口及派生数据刷新；⑤ 完善策略编辑事务及配置变更通知。

**13a（pro_max bridge 前半）**：①（P0）统一 mapping/export_confirm 最终答复链路，修工作表身份、映射记忆、索引校验和字段丢失；② 重构 Runner 终态裁决与一次性收尾；③ 完整运行快照 + 导出参数快照；④ 项目载入/配置导入改事务式提交；⑤ 异步请求身份校验 + 分析计算移出 GUI 线程。

**13b（pro_max bridge 后半）**：①（P0）统一预览/专业分析/最终生成的有效数据快照及覆盖规则；②（P0）重构专业参数提交机制（派生计算、结果失效、失败回滚）；③ 预览与专业工作区生命周期绑定、增量同步；④ Runner 覆盖数据与回答改原子提交；⑤ 映射读取/导出路径/待确认操作版本状态机。

**14（pipeline）**：①（P0）统一 Pro/Pro Max 设置归一化与导出确认逻辑（整数键、倍率、容量清空、返回预览、字段丢失）；②（P0）重构取消状态机与进程池生命周期（取消传播、Manager 降级、任务回收、唯一终态）；③ 移除 Ultra Provider 全局 monkey patch 改实例级解析；④ 引入稳定分组 ID 与结构化任务结果；⑤ 合并两版公共调度器（内存策略、有界提交、真实超时）。

## 下一步

按 05–10 批同一条流水线：先抽查证伪（标识符 grep + 读源码）→ 复查结果发 GPT 自查 → 确认的修 → pytest / e2e 复验。
