## 逐模块结论

### pro/bridge/app.py
- 判定：❌ 有 bug
- 依据：`_start()` 已对文件列表、快速模式做批次快照，基础启动流程合理；但 Runner 生命周期、终态收口、对话框应答及预览参数存在一致性问题。
- 问题：
  - **P1｜Runner 生命周期未收口，可能持续占用内存。** `_start()` 每次创建以 `self` 为 parent 的 Runner，仅覆盖 `self._runner`，本模块没有销毁旧 Runner 的逻辑。若 Runner 未自行释放，其 summaries、数据提供器及关联资源可能随批次积累。建议在线程真正结束、预览不再依赖其数据后，断开连接并执行 `deleteLater()`，明确保留最近一次结果的生命周期。
  - **P1｜旧批次信号可能污染新批次。** `_set_state()` 收到终态即解除 `_busy`，而 `_on_finished()`、`_on_failed()`、进度及对话框回调均未校验批次身份。若终态早于其他排队信号到达，新批次可能收到旧结果、状态或进度。建议引入 `run_id`，所有 Runner 回调按批次过滤，并统一终态收口。
  - **P1｜启动异常可能导致永久 busy。** `_runner.start()` 在置 `_busy=True` 后调用，没有异常回滚；Runner 导入、构造失败也没有业务级错误反馈。建议将创建、连接、启动纳入统一异常处理，失败时恢复状态并清理资源。
  - **P1｜失败路径依赖 Runner 额外发送终态。** `_on_failed()` 仅写日志，`_on_finished()` 也不负责解除 busy；若 Runner 某条异常路径只发送 `failedRun`，主窗将无法再次启动。建议统一完成、失败、取消的幂等收口函数，并核对 Runner 信号契约。
  - **P1｜对话框两条入口策略不一致。** `_emit_dialog_request()` 支持 UI 对话框，而 `_on_dialog_requested()` 无条件自动答复。`PreviewAppBridge` 虽然覆盖了后者，但直接使用 `AppBridge` 时仍可能绕过人工确认。建议合并为唯一分发函数，并确认 Runner 与 ReplyChannel 不会重复投递同一请求。
  - **P1｜应答缺少批次隔离。** `answer()`、`cancelDialog()` 始终操作当前 `self._channel`。若旧窗口延迟应答，且新旧 ReplyChannel 的 token 可重复，可能答复错误批次。建议绑定请求所属 channel 和 `run_id`，过期请求直接丢弃。
  - **P1｜基础 AppBridge 未正确接入共享配置。** 构造函数接收 `strategy_cfg`、`mapping_cfg`，却没有初始化 `_cfg`；`_start()` 读取的快速模式和传给 Runner 的配置可能始终为默认值。建议显式增加 `config_manager` 参数，贯穿整个桥层。
  - **P1｜自动导出确认可能丢失已有设置。** `_auto_reply(KIND_EXPORT_CONFIRM)` 固定返回空 `multipliers`、`billings`，只继承高亮。若 payload 携带已编辑倍率、容量，自动路径将无法原样回传。建议与 `ExportConfirmSession` 共用默认答复构造逻辑，并核对 Runner 对空字典的合并语义。
  - **P1｜预览倍率非法值处理不完整。** `requestPreview()` 中数值 `0` 被 `or 1.0` 替换，而字符串 `"0"` 会转换成 `0.0`；负数、NaN、Inf 也可进入渲染。建议统一使用业务模型的倍率校验函数，明确零值是否合法，并检查有限性。
  - **P1｜异步预览读取可变 Runner 数据。** `_render()` 延迟访问 `runner.summaries[index]` 和 `runner.data_provider`，请求时的下标检查不能保证执行时仍有效。建议捕获稳定的 summary、provider 引用，明确 provider 的线程安全及释放时机，并在换批时使旧预览请求失效。
  - **P2｜新批次未重置进度。** `_start()` 未清零 `_progress`、`_progress_max`，启动后可能短暂显示上一批进度。建议在进入 `starting` 前统一重置并通知。
  - **P2｜取消缺少状态限制。** `cancel()` 只判断 Runner 是否存在，完成后仍可取消旧 Runner，连续点击也会重复发出请求。建议增加 busy、取消中及终态判断。
  - **P2｜预览标题及选项存在口径分叉。** `requestPreview()` 固定标题模板，仅传递部分绘图参数；若该入口承担正式预览，可能与最终导出不一致。建议与正式预览、导出共享 `PlotOptions` 和标题解析逻辑。
- 优化建议：
  - 将状态文案、终态集合提为模块常量，避免每次 `_set_state()` 重建字典。
  - 用规范化后的实际渲染参数构造缓存键，避免缺省值与显式默认值生成不同缓存项。
  - Runner 的 GUI 回调显式声明 `@Slot`，跨线程连接明确指定排队连接，减少线程归属依赖。
  - 删除构造阶段立即被首次启动替换的 ReplyChannel，或将其改为按批次统一创建。

### pro/bridge/async_task.py
- 判定：✅ 正确
- 依据：`AsyncTask.run()` 将后台计算与 Qt 信号通知分离，成功、失败路径互斥，ticket 能支持调用方过滤过期结果；本批调用方也显式使用了 `QueuedConnection`。
- 问题：无。
- 优化建议：
  - 增加 ticket、任务函数及返回值的类型标注。
  - 对需要诊断的后台异常保留任务名称、ticket 等日志上下文。
  - 后续如需取消长任务，可增加可选的协作式取消标记；当前 ticket 仅能解决结果过期，不能终止计算。

### pro/bridge/preview_app.py
- 判定：❌ 有 bug
- 依据：`PreviewAppBridge.__init__()` 在父桥及其子桥构造完成后才设置 `_cfg`，共享配置并未完整传递；`cancel()` 和 `attach_engine()` 还存在生命周期边界问题。
- 问题：
  - **P1｜配置注入不完整。** `super().__init__(parent)` 没有传入 services 的配置，父桥中的 StrategyBridge、MappingBridge 已按各自默认配置初始化，之后设置 `_cfg` 不会修正它们。可能出现预览与 Runner 使用 Config，而映射历史使用独立 QSettings 的情况。建议先取得统一 cfg，再构造父桥及全部子桥。
  - **P1｜services 未传入时可能丢失实际配置。** `_cfg` 从原始 `services` 参数获取；如果 PreviewBridge 内部自行创建默认服务，本桥仍得到 `None`。建议在唯一组合入口创建服务实例，禁止不同层独立推断配置。
  - **P1｜取消顺序存在继续执行窗口。** `cancel()` 先调用 `_preview.finish(False)`，再调用 Runner 的 `cancel()`。若 `finish(False)` 会立即解除后台等待，Runner 可能在取消标记设置前继续推进。建议先标记批次取消，再关闭预览、解除等待，并保证整个过程幂等。
  - **P2｜ImageProvider 跨引擎复用存在所有权风险。** `attach_engine()` 仅防止重复绑定同一 engine；若更换 engine，可能把同一个 provider 注册到多个拥有其所有权的引擎。建议限制单引擎绑定，或为新引擎创建独立 provider 并明确旧对象释放顺序。
- 优化建议：
  - 将 `_on_dialog_requested()` 的策略合并到 AppBridge，删除重复实现。
  - 将 `shutdown_preview()` 纳入统一应用关闭流程，同时处理 Runner、预览调度器及图像缓存。

### pro/bridge/preview_services.py
- 判定：❌ 有 bug
- 依据：旧业务模块加载具备基础失败回滚，但 `from_environment()` 的模块缓存键以及专业模式接口与原生服务不一致，存在错误复用和调用失败风险。
- 问题：
  - **P1｜动态模块缓存不区分源文件路径。** `from_environment()` 使用固定的 `_loomgrid_preview_legacy_api` 模块名。首次加载 A 后，即使环境变量改为 B，仍会复用 A。建议以规范化路径生成缓存键，或比较模块 `__file__`，路径不一致时明确拒绝或重新加载。
  - **P1｜专业模式接口与 NativePreviewServices 不兼容。** `choose_professional()`、`professional_window()` 的参数名称、数量及顺序均不同，同一 PreviewBridge 调用方式无法保证兼容两套实现。建议定义统一服务协议，旧版差异在适配器内部转换。
  - **P1｜`manage_strategies()` 可能返回方法对象。** `getattr(dialog, "result", None)` 在旧对话框没有自行覆盖 `result` 属性时，会取得继承自 QDialog 的 `result()` 方法，而不是策略结果。建议使用专用结果属性或 getter，并校验返回类型。
  - **P2｜`PlotOptions` 参数可能重复。** `professional_window()` 固定传入 `fit_types=[]`，若 `options` 已含该字段会触发重复关键字异常。建议先复制 options，再按业务规则 `setdefault` 或显式覆盖。
  - **P2｜配置工厂参数校验不完整。** `LOOMGRID_CONFIG_FACTORY` 仅检查是否存在冒号，未检查模块名、函数名非空及目标是否可调用。建议提前校验并提供明确错误信息。
  - **P2｜缓存大小未校验。** `cache_size` 直接 `int()`，旧模块配置非法时会抛异常，零或负数也可能传入缓存实现。建议统一校验并设置合理回退值。
- 优化建议：
  - 抽取旧模块加载、配置工厂解析和服务能力校验三个独立函数。
  - `reload_holiday()` 与原生实现共用一个适配辅助函数，避免后续缓存失效逻辑漂移。
  - 启动时验证旧模块所需符号，避免进入专业模式或渲染阶段才发现接口缺失。

### pro/bridge/preview_services_native.py
- 判定：❌ 有 bug
- 依据：基础绘图、日期及节假日能力的委托关系清晰，但 `_parse_month_num()` 存在明确非法值误判，专业模式接口也不满足其声明的同形服务契约。
- 问题：
  - **P1｜月份解析会将非法负数识别为合法月份。** `_parse_month_num(-1)`、`_parse_month_num("-1")` 经 `split("-")[1]` 后返回 `1`；`"abc-05"`、`"2025-05-99"` 同样会返回 `5`。若结果用于月份策略选择，可能直接套错策略。建议明确允许的月份格式并完整匹配，再检查 `1..12`，同时与旧版统一修正。
  - **P1｜专业模式服务契约与旧适配器不同。** `choose_professional()`、`professional_window()` 新增显式配置及设置模型参数，且调整了位置顺序，无法透明替换旧服务。建议统一公开接口，Native 内部再转发给 ProfessionalFlow。
  - **P2｜`parent` 参数被静默忽略。** 两个专业模式方法接收 `parent`，但未传递给 flow。若调用方依赖父窗口关系实现模态、置顶或关闭联动，将与预期不一致。建议透传，或从统一协议中删除该参数。
  - **P2｜未绑定 flow 的失败时机偏晚。** `_require_professional_flow()` 在用户实际操作时才抛异常。建议启动时完成绑定检查，未初始化时明确禁用对应入口。
  - **P2｜文件说明已经过期。** 顶部仍声明专业模式返回 `None` 或抛 `NotImplementedError`，实际已委托 ProfessionalFlow；“13 个能力”和“同形”描述也需重新核对。建议同步更新接口说明。
- 优化建议：
  - 将月份解析迁移到公共业务模型，避免长期维护复制版本。
  - 使用 Protocol 或抽象接口约束服务签名，并对两套服务运行相同契约测试。
  - 把节假日函数替换、可用性更新及缓存失效封装成统一操作，避免后台渲染期间出现短暂混合状态。

### pro/bridge/mapping.py
- 判定：❌ 有 bug
- 依据：异步 ticket、工作表缓存、dirty/ready 门禁以及跨页撤销总体设计合理；主要问题集中在工作表状态恢复不完整、历史配置容错、刷新失败后的旧数据有效性及异步资源回收。
- 问题：
  - **P1｜工作表缓存没有保存 `_mode`，识别行为会串表。** `_save_cache()` 不保存 mode，`selectSheet()` 命中缓存也不恢复；但 `_recommend()` 根据 `_mode == "initial"` 决定是否使用 payload 的 suggested。A 表初始读取、B 表刷新后切回 A，可能错误忽略 A 的建议。建议将识别来源或页面 mode 纳入每张表的缓存，避免使用全局 `_mode` 判断页面语义。
  - **P1｜刷新失败后可能重新启用旧列名。** `_on_load_error()` 保留旧 `_state` 和 `_page`；之后 `setOption()` 只要参数合法就清空 `_error`，当参数重新等于旧 options 时 `_editable()` 可恢复为真。尤其是同参数刷新失败后，可能继续提交已失效文件的旧映射。建议区分参数校验错误与读取错误，读取失败必须经成功重读或明确恢复旧页面才能解除。
  - **P1｜异步结果处理异常缺少兜底。** `_on_loaded()` 直接访问 `page["columns"]`、`page["options"]`，调用 `MappingState()`、`_recommend()` 也没有完整异常保护。异常发生时可能留下半更新页面，且没有可操作的错误提示。建议先在局部变量中构造并验证完整新页面，成功后原子替换；失败统一进入错误处理。
  - **P1｜本地历史记录只校验 JSON 语法，不校验结构。** `LocalMappingConfig._read()` 可返回字符串、字典、`null` 或含非字典项的列表；`add_map()`、`recommend()` 随后可能在遍历或 `.get()` 时报错。建议按 key 校验结构和必要字段，过滤损坏记录并保留诊断日志。
  - **P1｜历史推荐忽略列结构。** `LocalMappingConfig.recommend(fp, sheet, columns)` 完全未使用 columns，仅凭文件名模式和工作表选择最后一条记录。相同命名、不同表结构可能误用历史字段；实际危害取决于 `MappingState.recommend()` 的二次校验。建议至少校验关键列兼容性，优先匹配列结构更接近的记录。
  - **P1｜应用上次配置失败时撤销链可能被破坏。** `useLast()` 在同参数路径先清空 `_previous_page` 再调用 `apply_last()`；异参数路径的 `_on_loaded()` 也只保存旧 page/state，不保存完整撤销上下文。应用失败可能丢掉原有跨页撤销能力。建议成功后再提交撤销快照，失败完整恢复旧上下文。
  - **P1｜配置保存的两项操作异常相互影响。** `confirm()` 将 `set_last_map()` 和 `add_map()` 放在同一 try 中；若前者抛异常，即便用户明确勾选保存，后者也不会执行。建议独立执行并分别报告结果，或者按明确的事务语义统一提交。
  - **P2｜同时存在多工作表时初始 sheet 可能选错。** `begin()` 只在 sheets 为空时使用 payload.sheet，否则固定 `_sheet_index=0`。若 Runner 指定当前工作表且同时提供完整列表，将默认打开第一张。建议优先定位 payload.sheet 或约定的 sheet_index。
  - **P2｜`sheets` 类型缺少校验。** 字符串会被逐字符拆分，显式 `None` 会导致初始化异常。建议规范化成非空工作表名列表，并处理重复名称。
  - **P2｜智能推荐优先级过于单一。** `_recommend()` 只要 smart 的 `date_col` 存在就完全不查询历史，即使其他关键字段缺失。建议按映射完整度决定是否补充历史字段，同时保留现有智能优先规则。
  - **P2｜撤销提示语义错误。** `undo()` 恢复 `_previous_page` 时固定提示“已撤销智能识别”，实际该快照来自跨参数的“上次配置”。建议按操作来源设置提示。
  - **P2｜失效操作没有真正停止后台读写。** `invalidate()` 的 `_pool.clear()` 只清除未启动任务；旧读取及示例写入仍可能运行。快速取消再打开时，旧任务会占用线程，示例同名写入还有并发冲突风险。建议为长任务增加协作式取消，示例写入采用独立临时文件及原子替换。
  - **P2｜工作表及页面缓存失效后仍保留。** `invalidate()` 未清理 `_cache`、`_page`、`_state`、`_payload` 等对象，直到下次 `begin()` 才被替换。建议在确认不再需要恢复后释放，并发送对应页面及表单通知。
  - **P2｜窗口尺寸读取与保存校验不对称。** `saveSize()` 限制最小值，`savedSize()` 未验证历史值。建议读取后执行相同下限及合理上限检查。
- 优化建议：
  - 将每张工作表的 state、page、pending、mode、error、status、previous 封装成独立会话对象，降低缓存字段遗漏风险。
  - `ui["ready"]` 与 `_editable()` 使用同一判定函数，避免后续条件漂移。
  - `ui` 中 `dict.get()` 的默认实参会提前计算 `len(self._app.files)`；即使 payload 已有 `batch_multi_file`，仍会重建文件列表。建议改用显式分支。
  - 为历史记录设置数量上限，避免 QSettings 中整份 JSON 随使用时间持续增长。
  - 将读取任务与示例生成任务分离，避免非关键任务占用映射读取线程。

### pro/bridge/file_input.py
- 判定：❌ 有 bug
- 依据：文件去重、统计刷新、运行期禁改以及异步目录扫描的主流程正确；但扫描完成回调存在可复现的信号重入窗口，路径归一化和失败隔离也不一致。
- 问题：
  - **P1｜扫描完成先解除 scanning，再合并结果，存在信号重入丢文件。** `_on_collected()` 先调用 `_set_scanning(False)`，该方法同步发送 `scanningChanged`；若监听方立即启动处理，AppBridge 会使用旧列表启动，随后 `_on_collected()` 因 `_app.busy` 直接返回，整批扫描结果丢失。建议先完成结果校验和合并，最后再解除 scanning，并使用 `finally` 保证状态释放。
  - **P1｜单文件异常可能拖垮整批扫描。** `collect()` 使用列表推导批量调用 `file_row()`；若某个文件扫描后被删除、权限变化，且 `file_row()` 抛异常，整个任务失败，其他有效文件也不会合并。建议逐文件捕获可恢复的文件系统异常，累计 skipped 和错误明细。
  - **P1｜同步添加路径异常缺少隔离。** `addFiles()` 的 `isfile()` 与 `file_row()` 之间存在文件变化窗口，后者异常可能直接退出槽函数，并使此前已构建的 rows 未提交。建议与后台扫描共用安全的文件行构造函数。
  - **P2｜添加与删除的路径口径不同。** `addFiles()`、`dropFiles()` 接受 QUrl 和 `file:` URI，但 `removeFiles()` 直接交给 `path_key()`，传入相同 URL 可能无法删除，甚至类型异常。建议统一经过 `local_path()` 和规范化函数。
  - **P2｜没有扫描取消及重新扫描机制。** scanning 期间所有添加、删除、清空操作均被拒绝，且没有 cancelScan；`_ticket` 实际难以发挥主动失效作用。建议增加取消入口，并允许旧任务结果被明确废弃。
  - **P2｜目录探测依然可能阻塞 GUI。** `addFiles()` 在主线程遍历执行 `os.path.isdir()`，纯文件路径还会逐个执行 `isfile()`、`file_row()`；大量文件或网络盘可能导致主窗无响应。建议大批量输入统一走后台任务。
  - **P2｜空拖放仍启动后台任务。** `dropFiles([])` 或全部为非法 URL 时也会进入 scanning，产生无意义状态变化。建议规范化后先过滤空路径，空集合直接返回并按需提示。
  - **P2｜`canDrop()` 有潜在假阴性。** `max_probe=64` 下，若前 64 个条目均不支持而后续有合法文件，是否被拒绝取决于 `has_supported()` 的截断语义。建议探测预算耗尽时允许进入正式扫描，或明确区分“不支持”和“尚未确定”。
- 优化建议：
  - 复用文件规范化、支持性检查、异常处理和统计逻辑，减少拖放与文件选择器两条路径的行为差异。
  - 将 `_rows` 与 `_keys` 的一致性作为单元测试断言，覆盖重复添加、部分删除、清空后重新添加。
  - 大列表场景可逐步改为 `QAbstractListModel` 增量通知，避免每次 `changed` 都复制全部 rows。
  - 目录扫描上限及支持格式提示从公共模型常量生成，避免硬编码文案与实际规则漂移。

### pro/bridge/export_confirm.py
- 判定：⚠ 有疑点
- 依据：ListModel 角色映射、可见集合变化检测、目录防抖及 wire 转换整体合理；倍率、容量、勾选范围及文件名冲突等核心计算由 `ExportConfirmSession` 承担，本模块无法独立确认其业务正确性。
- 问题：
  - **P1｜无会话情况下多个公开槽会抛出未处理异常。** `_require_session()` 在 `start()` 失败后会抛 `RuntimeError`，而 `edit()`、`batch()`、`resetCustom()`、`acceptResult()` 等均在 try 外调用它；选择、勾选等方法也未保护。建议公开槽统一判断会话有效性，返回失败值或忽略过期事件，异常记录日志。
  - **P1｜`stop()` 未结束会话。** 仅停止 `_path_timer`，旧 `_session` 和 `_visible` 继续有效。窗口关闭后若残留延迟编辑、重复确认或返回事件，仍可能修改或提交旧会话。建议区分暂停定时器与结束会话，结束时使会话失效并清理模型。
  - **P1｜目录防抖与立即确认存在一致性风险。** `setOutputDir()` 延迟 300ms 刷新路径，`acceptResult()` 直接调用 `session.result()` 后停止定时器。若 `result()` 未自行重新计算路径、重名及状态，可能按新目录提交却沿用旧预览判断。建议确认前同步刷新并校验，或由 Session 明确保证 `result()` 始终基于最新目录重算。
  - **P1｜返回预览路径缺少错误处理。** `returnResult()` 直接执行 `return_result()` 和 `_wire_result()`；`acceptResult()` 的 `_wire_result()` 也位于异常处理之外。若转换中遇到非法索引键或异常数据，会出现未捕获异常。建议将业务结果构造与 wire 转换纳入同一失败处理流程。
  - **P1｜批量编辑返回值处理不一致。** `batch()` 检查 `batch_billing()` 的布尔结果，却忽略 `batch_multiplier()` 的返回值。若后者也以 `False` 表示校验失败，桥层将错误返回成功。需要核对 Session 契约，统一为布尔返回或异常机制。
  - **P1｜单行通知可能遗漏联动行。** `setChecked()`、`setHighlight()`、`edit()` 只通知指定 idx。若 Session 会同步修改其他 marked 行、同名路径冲突状态或联动统计行，其他 delegate 不会更新。建议由 Session 返回实际受影响的 idx 集合，按集合通知。
  - **P2｜非法 idx 的处理依赖 Session。** `pick()`、`setChecked()`、`setHighlight()` 未处理不存在或过期的 idx；模型 reset 后旧 delegate 的事件可能仍到达。建议在公开槽进行存在性检查，或约定 Session 对未知 idx 安全忽略。
  - **P2｜路径刷新失败仍保留旧预览。** `refreshPaths()` 异常后只发送 warning，没有标记路径预览失效。建议增加路径有效性状态，避免用户将旧路径误认为当前目录的实际输出结果。
  - **P2｜窗口位置恢复判断过宽。** `restoreWindow()` 只要求矩形与屏幕有交集，哪怕只剩一个角可见也会恢复。建议保证标题栏或最小可操作区域可见，并按当前屏幕可用范围修正。
  - **P2｜QSettings 命名空间与映射模块不同。** 本模块使用 `LoomGrid/Pro`，MappingBridge 使用 `LoomGrid/LoomGridPro`。若非刻意兼容历史版本，窗口配置会分散，迁移和重置不完整。建议统一命名空间并兼容读取旧值。
- 优化建议：
  - `_notify(idx=...)` 目前线性查找可见行，可维护 `idx → visible_position` 索引。
  - 根据实际修改字段发送对应 roles，减少当前全部角色的重复求值。
  - 当 `only_custom=False` 且操作不会改变成员集合时，避免生成 before/after 两份完整索引列表。
  - `_set_visible()` 和 `start()` 的模型重置流程可统一封装。
  - 增加 `active`、`pathsRefreshing`、`canAccept` 等只读属性，将会话有效性显式提供给 QML。

### pro/bridge/main_window.py
- 判定：❌ 有 bug
- 依据：主窗工具与 Runner、文件列表分离的架构合理，配置导入采用待确认机制；但导入后的运行时配置同步、保存失败判断、窗口恢复以及完成通知存在一致性问题。
- 问题：
  - **P1｜导入配置后快速模式显示与实际运行可能相反。** `resolveImportConfig()` 成功后未刷新 `_quick_mode`；而 `AppBridge._start()` 每批重新读取 cfg。共享配置的情况下，可能出现开关显示关闭但实际按快速模式运行。建议导入成功后重新加载可即时生效的设置，并发送对应 Changed 信号。
  - **P1｜导入后输出目录缓存没有同步。** `_output_dir` 仍保留旧值，`prepareOutput()`、`openOutput()`、`copyOutput()` 继续使用旧目录；后续保存还可能覆盖新导入的配置。建议导入后统一刷新主窗配置快照，或严格执行所有配置重启后生效，不能混用两种策略。
  - **P1｜配置写入仅处理抛异常，不处理显式失败。** `setQuickMode()`、`setOutputDir()` 和 `saveWindowGeometry()` 未检查 `set_app()` 的返回值。若 Config 采用 `False` 表示落盘失败，界面仍会更新为保存成功。建议核对配置契约，统一处理异常和显式 `False`。
  - **P1｜运行期间缺少配置导入的桥层保护。** `requestImportConfig()`、`resolveImportConfig()` 不判断批次是否执行中。如果配置对象被 Runner、预览及策略桥共享，导入可能在同一批次中途更换业务参数。建议由组合层提供 `can_modify_config` 判断，运行中禁止覆盖配置，或为批次冻结所有依赖配置。
  - **P1｜异常钩子不能可靠支持多实例或非顺序卸载。** `restore_exception_hook()` 在系统 hook 已被其他对象替换时仍会清空自身 previous 引用；若之后其他对象恢复到本 hook，原始异常链可能已经断开。建议将 hook 作为应用级单例资源，并由统一生命周期管理器安装、恢复。
  - **P1｜生成结果可能把全部失败描述为完成。** `notify_generation_finished()` 即使 `paths=[]` 且 `failed` 非空，也会发出“成功生成 0 张”“完成”及正常完成对话框。若上游允许全失败进入此方法，会形成错误业务反馈。建议区分全部成功、部分成功、全部失败和无有效输出四种结果。
  - **P2｜完成通知中的配置读取可能中断整个完成流程。** `auto_open_dir` 的 `app_set()` 位于 try 外；若配置读取异常，后续状态及 `generationDialogRequested` 都不会发出。建议将自动打开目录作为独立非关键步骤，失败不能阻断完成报告。
  - **P2｜保存窗口几何信息缺少异常保护。** `saveWindowGeometry()` 直接调用配置写入，在关闭过程中失败可能触发全局致命异常提示。建议捕获异常并记录警告，不影响退出。
  - **P2｜窗口恢复只判断相交，不限制超大尺寸。** `_restore_geometry()` 对历史宽高只设下限，未限制上限；分辨率降低或历史配置损坏时，可能恢复成远大于屏幕的窗口。建议按目标屏幕 availableGeometry 限制尺寸和位置，保证标题栏可操作。
  - **P2｜最大化状态与普通窗口尺寸存在事件顺序风险。** `_remember_normal_geometry()` 依赖当前 visibility，最大化、还原时几何信号和 visibilityChanged 的平台顺序不同，可能误记过渡尺寸。建议对最大化/还原过程做延迟确认，或使用平台提供的可靠普通窗口几何信息。
  - **P2｜主窗口销毁后没有清理绑定。** `bindWindow()` 持有 `_window`，没有监听 `destroyed`，若窗口被重新创建，可能继续访问已删除的 Qt 对象或拒绝新绑定。建议在销毁后清空引用。
  - **P2｜启动清理失败可能阻断全部启动通知。** `startupNotices()` 在调用 `cleanup_temp_files()` 前就设置 `_startup_notices_sent=True`。若清理异常未被底层吞掉，后续字体、配置恢复和权限提示全部丢失，也不能重试。建议将清理操作独立容错。
  - **P2｜配置导入确认没有超时或关闭兜底。** `_pending_import` 仅在 `resolveImportConfig()` 中清空；若确认窗口异常关闭且未回调，后续导入将一直被拒绝。建议确保 reject、关闭、销毁均完成取消收口。
- 优化建议：
  - 抽取 `_reload_runtime_preferences()`，统一处理初始化及配置导入成功后的快速模式、输出目录同步。
  - `setOutputDir()` 可在确认无需重复持久化后提前判断相同值，减少磁盘写入。
  - 主窗与导出确认窗口共用屏幕可见性检查、窗口尺寸修正函数。
  - 将打开文件夹、打开报告的系统调用错误处理抽为公共方法。
  - 启动阶段多个延迟提示建议通过消息队列顺序展示，避免同时弹出相互覆盖。

## 全局问题

### 1. 批次生命周期缺乏统一所有者（P1）

当前存在 Runner、ReplyChannel、PreviewScheduler、PreviewBridge、MappingBridge、ExportConfirmBridge 等多个独立生命周期，局部使用 ticket 不能替代全局批次隔离。

建议统一引入批次上下文，至少包含：

| 字段 | 用途 |
|---|---|
| `run_id` | 唯一标识当前批次 |
| `runner` | 当前执行对象 |
| `channel` | 当前请求应答通道 |
| `cancel_requested` | 幂等取消标记 |
| `terminal` | 终态幂等收口 |
| `config_snapshot` | 本批次业务配置快照 |
| `pending_dialogs` | 当前有效的人工交互请求 |

终态与线程退出应分开管理：**业务完成不等于后台线程已经结束，也不等于预览数据可以立即释放。**

### 2. 配置存在多套来源，不能保证显示、执行、保存一致（P1）

当前至少存在：

- `MainWindowTools._config`
- `AppBridge._cfg`
- `StrategyBridge` 自身配置
- `MappingBridge._cfg` / `LocalMappingConfig`
- `PreviewServices.cfg` / `NativePreviewServices.cfg`
- 两套不同应用名称的 QSettings

最明显的后果是快速模式、映射历史、导入后的配置及预览设置可能不一致。

建议由应用组合入口创建唯一业务 Config 实例，显式注入全部依赖。QSettings 仅保留纯 UI 状态，业务配置是否允许使用其作为降级存储应有明确约定。

### 3. 自动路径与人工路径的业务结果缺少统一契约（P1）

自动预览、自动导出确认通过 AppBridge 手工构造答复，人工路径则由专用模型生成，后续增加字段时容易出现遗漏。

重点核对：

| 字段 | 主要风险 |
|---|---|
| `indices` | 自动选择范围与人工勾选范围不同 |
| `multipliers` | 自定义倍率被空字典覆盖 |
| `billings` | 自定义容量未继承 |
| `highlight_flags` | 索引键类型及高亮状态不一致 |
| `output_dir` | 主窗、预览、确认页使用不同目录 |
| `title_tpl` | 预览标题与实际导出标题不同 |
| `PlotOptions` | 显示选项及默认值分叉 |
| `quick_mode` | UI 显示与批次快照不一致 |

建议统一由业务模型提供默认答复、字段校验及序列化函数，Bridge 只负责交互和传输。

### 4. 异步任务仅实现结果失效，没有完整取消机制（P1）

MappingBridge 使用 ticket 的方向正确，但 `QThreadPool.clear()` 无法中断已经执行的任务。FileInputBridge 甚至没有主动取消入口。

建议统一异步任务规范：

- 后台任务只读取不可变输入快照。
- GUI 线程负责提交模型结果。
- 所有完成、失败回调校验 ticket 或 run_id。
- 长任务支持协作式取消。
- 任务退出前禁止释放其正在使用的数据提供器。
- 应用退出时明确停止新任务、请求取消、等待退出及释放资源的顺序。

### 5. 状态更新和 Qt 信号发送顺序需要统一（P1）

`FileInputBridge._on_collected()` 已存在明确的同步信号重入问题，AppBridge 的终态解除 busy 也存在相似风险。

建议统一遵循：

**校验请求有效性 → 完成内部数据提交 → 更新关联状态 → 最后发送通知信号。**

不能假设同线程 Qt 信号一定延迟执行。任何 `.emit()` 都可能立即触发 QML 或 Python 的其他槽函数。

### 6. 服务接口缺少可执行的兼容性约束（P1）

PreviewServices 和 NativePreviewServices 声称接口同形，但专业模式方法实际不兼容。

建议建立统一的 `PreviewServicesProtocol`，并对两套实现执行参数签名、返回类型、取消语义、异常语义及默认值一致性测试。

### 7. Bridge 层异常处理不够统一（P1）

当前存在三种不同处理方式：

- 捕获异常并发送用户提示；
- 吞掉异常，按默认值继续；
- 直接从 Qt Slot 抛出，进入全局异常钩子。

建议统一分级：

- 参数错误：返回失败并提供明确提示。
- 文件、权限、配置错误：允许重试，不破坏当前有效会话。
- 后台执行失败：进入明确失败终态。
- 非关键辅助功能失败：记录警告，不中断主流程。
- 真正未预期的程序异常：记录完整 traceback，交给全局异常钩子。

### 8. 本批建议补充的关键回归测试

| 测试场景 | 必须满足的结果 |
|---|---|
| 批次 A 结束后立即启动 B，A 延迟发出进度和完成信号 | B 状态、进度、结果不被污染 |
| Runner 构造或启动抛异常 | busy 恢复，可重新启动 |
| 映射、预览、确认阶段分别取消并立即重试 | 无旧窗口应答串批、无后台永久等待 |
| 连续执行 50 个批次 | Runner、provider、缓存资源不持续增长 |
| `scanningChanged(False)` 回调立即启动 | 新扫描文件全部进入本批次 |
| 目录扫描过程中部分文件被删除 | 其余有效文件仍成功添加 |
| A 表初始读取、B 表刷新、切回 A 智能识别 | A 的 suggested 和识别来源正确 |
| 映射刷新失败后重新设置相同参数 | 不允许无意提交失效列名 |
| 历史 JSON 为合法语法但错误结构 | 可恢复，不影响新配置保存 |
| 导入配置切换 quick_mode 和输出目录 | UI、Runner、实际输出目录一致 |
| 修改输出目录后 300ms 内立即确认 | 最终路径与重名校验基于新目录 |
| 导出确认初始化失败后残留 delegate 调用槽 | 不抛未处理异常、不提交旧会话 |
| 自动与人工确认使用相同倍率、容量、高亮 | 最终业务结果一致 |
| 月份输入 `-1`、`13`、`abc-05`、空值 | 不错误套用合法月份策略 |
| 两套预览服务执行相同专业模式调用 | 参数、结果、取消行为一致 |
| 全部图表生成失败 | 不展示正常成功完成状态 |

本批未发现仅凭所给代码即可确定的 P0 级问题。倍率与容量的具体计算、映射字段最终打包、索引键转换及 Runner 信号顺序仍需要结合对应 model、contracts、pipeline 实现交叉验证，不能仅凭 Bridge 判定全部正确。

## 最值得改的 Top 5（按收益）

| 排名 | 优先级 | 改动 | 主要收益 |
|---|---|---|---|
| 1 | P1 | **统一 Runner 批次生命周期、应答通道、取消及终态收口** | 同时消除串批、错误应答、永久 busy、重复取消及长期资源积累风险 |
| 2 | P1 | **统一 Config 注入，修正导入后的运行时配置同步** | 保证快速模式、映射历史、策略、预览和 Runner 使用同一业务配置 |
| 3 | P1 | **统一自动/人工预览与导出确认的数据契约，并统一两套 PreviewServices 接口** | 防止倍率、容量、高亮等字段丢失，减少专业模式运行时调用失败 |
| 4 | P1 | **修复 MappingBridge 的页面状态隔离、失败回滚及历史配置校验** | 降低错误字段映射进入正式计算的风险，保证多工作表识别、撤销和重试可靠 |
| 5 | P1 | **修复文件扫描信号重入、单文件异常隔离及异步取消机制** | 避免整批文件遗漏、扫描失败全损及大目录操作阻塞，提高批量导入稳定性 |