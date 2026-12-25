建议分两步落地：**先接通已有通知队列，补齐完成页和失败明细；再给 Runner 增加失败任务重放能力。** 不必新建页面路由。

### 1. Main.qml：复用 MainNoticeQueue

在根窗口下实例化队列，加一个 QtQuick.Controls `Dialog` 作为统一通知宿主：

```qml
MainNoticeQueue {
    id: notices
    // 按组件声明注入 tools 等依赖
}

Dialog {
    id: noticeDialog
    property var item: notices.current
    visible: !!item
    modal: true
    anchors.centerIn: parent
    width: Math.min(560, parent.width - 48)
    closePolicy: Popup.NoAutoClose
    background: Rectangle {
        color: theme.bgPanel
        radius: 12
    }
    contentItem: ColumnLayout {
        ScrollView {
            Layout.fillWidth: true
            Layout.maximumHeight: 320
            TextArea {
                text: noticeDialog.item?.message ?? ""
                color: theme.textPrimary
                readOnly: true
                selectByMouse: true
                wrapMode: TextEdit.Wrap
            }
        }
        Flow {
            // 按通知类型生成操作按钮
        }
    }
}
```

- generation：显示目录、打开目录、复制路径、打开报告（report 非空）、返回预览（canReturn）、关闭。
- 普通通知：确定；question：确认/取消。按钮统一调用 `notices.resolve(action)`，action 字面量沿用现有实现。
- 接好日志、状态、返回预览等回调，删除重复的 `onLogRequested`；确认 `app.finished` 到 `notify_generation_finished` 已接通且仅调用一次。

### 2. 失败明细：不改信号签名

首版直接合并 message，取消原先单独的失败 warning，避免连续弹两窗。

```python
msg = completion_text(output_dir, len(paths), report_path)
if failed:
    msg += f"\n\n失败 {len(failed)} 项\n{failure_text(failed)}"
self.generationDialogRequested.emit(
    msg, output_dir, report_path or "", can_return_preview)
```

明细可滚动、复制；结构化失败数据另留给重试，不解析展示文本。

### 3. 重试失败项：按图表任务重放

**不建议重新 start 全部，也不建议仅按文件过滤。**

- Runner 在 mapping 确认后保存可重放的任务快照：源文件、原分组标识、已确认 mapping、生成参数。失败时收集对应快照。
- `_on_finished` 缓存 `retry_tasks`，暴露 `canRetry` 属性及 `@Slot() retryFailed()`。
- `RunSpec` 增加可选 `retry_tasks`；重试新建 Runner，直接进入生成循环，跳过 `_ask_mappings`，复用已确认配置。仅设 `use_mapping_dialog=False` 不保证复用原映射。
- 完成窗增加重试按钮，绑定本轮任务标识，防止旧通知误重试。重试后仅保留仍失败项；取消、读取失败且无任务快照者不纳入。

### 4. 测试判据

- **normal/quick**：断言完成窗出现一次、目录正确、报告按钮按需显示、关闭后队列清空。
- **新增 partial_retry**：注入 3 个任务中 1 个首次生成失败；断言明细可见、重试仅执行该项、mapping 弹窗次数不增加、成功后重试入口消失。
- **cancel/badonly**：无虚假成功提示，无可重放任务时不显示重试。