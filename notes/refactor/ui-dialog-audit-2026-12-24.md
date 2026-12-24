# UI 对话框逐按钮点击审计 · 2026-12-24（夜 · 二轮）

工具：`tools/ui_dialog_audit.py`（离屏 QML + `QTest.mouseClick`）；数据 `build_release/ui_dialog_audit.json`

## 根因修正：上一轮说的「真点过」其实没点成

- `ui_dialog_audit._click` 和 `e2e_pro._click_dialog_button` 都把 `QTest.mouseClick` 的第一个参数
  传成了 QML 对话框对象（QQuickItem）。`QTest.mouseClick` 只接受 QWindow / QWidget → 抛 TypeError →
  被 `except: continue` 吃掉 → 返回 False → 走 fallback（`pv.finish(True)` / `QMetaObject.invokeMethod`）。
- 改成把事件发给 `btn.window()`（QQuickWindow，场景坐标）后：
  - MappingDialog「确认」第一次点成：state 从 mapping 直接进 scanning（之前一直停在 mapping）。
  - e2e_pro 5 个场景重跑 5/5 PASS，notes 里无「退回 pv.finish」字样。

## 本轮真点过的对话框（QTest 真鼠标 → QQuickWindow）

| 对话框 | 按钮数 | 点击 | 结果 |
|---|---:|---|---|
| MappingDialog | 52 | 「确认」 | ok → state scanning |
| PreviewDialog | 163 | 「确定」 | ok → confirm |
| ExportConfirmDialog | 44 | 「确定生成」 | ok → generating → done |
| StrategyManager | 71 | 「添加策略组」/「关闭」 | 两次都 ok |
| ProfessionalModeDialog | 8 | 「纯光伏消纳」→「进入分析」 | ok；对话框关闭（choose 返回） |
| ProfessionalWindow | 65 | 「关闭」 | ok（command 返回后立刻枚举，窗口已创建） |

## 新发现（本轮）

1. **e2e 装配缺 ProfessionalFlow**：`e2e_pro.EngineBundle` 没做 `services.bind_professional_flow(...)`，
   点「专业模式」报「专业分析窗口服务尚未初始化」（`pro/app.py` 里有绑）。已在 EngineBundle 补上
   `ProfessionalFlow(engine)` 绑定。
2. 绑上后：chooser 能开；模式 A 被 `mode_errors` 拦住（夹具没有省份策略/容量线）→ 选 B →
   「进入分析」→ 对话框关闭 → **ProfessionalWindow 创建并显示**（65 个按钮，点「关闭」ok）。
   之前报「not created」是 audit 时序问题：等的时候先点了 PreviewDialog「确定」，预览会话一关窗口也跟着没了。
   改在 `command('professional')` 返回后立即枚举 → 拿到了。
3. StrategyManager 的省份树在 e2e 隔离配置下是空的（strategies.json 无省份）→ 点「添加策略组」→
   `beginGroup` 报「省份已不存在」→ 弹 alert；「新建策略组」子窗口未出现。要复现需先点「新建省份」
   （prompt 输入）——本轮未做。
4. PreviewDialog 的「专业模式」按钮在离屏窗口下 QTest 命中不到（在滚动可见区外），改用其 onClicked
   同一入口 `bridge.preview.command('professional')` 打开 chooser（脚本里有注释）。

## 仍然没点到的

- StrategyManager「新建省份」prompt / 「新建策略组」子窗（GroupEditor）/ 「编辑选中组」「删除选中组」。
- Pro Max 各对话框（e2e_promax 仍走 `pv.finish()` API，未做鼠标点击审计）。
