# qml_kit · Pro / Pro Max 共享 QML 组件套件

这里放**两端逐字相同**的 QML 组件（单一真源）。`pro/qml/`、`pro_max/qml/` 的页面通过相对目录 import 引用：

```qml
import "../../qml_kit"        // pro/qml/X.qml
import "../../../qml_kit"     // pro/qml/strategy/X.qml
```

## 内容

- 基础控件：`LgCheck` `LgRadio` `LgCombo` `LgSpin` `LgSlider` `LgTextField` `LgMenu` `LgMenuItem` `LgPopupIn` `LgPopupOut` `LgWindowFade`
- 策略生成器：`StrategyStudio` `StrategyStudioChart`

## 规则

1. 新增一个两端共用的组件 → 放这里；只属于某一端的 → 放各自 `qml/`。
2. 应用目录里不再留同名副本；`tests/test_architecture_contracts.py` 会检查「用到的组件必须 import qml_kit、应用目录没有副本」。
3. 打包：`tools/pack_ui_exe.py` 的 `TARGETS[*]['data']` 已带 `('qml_kit', 'qml_kit')`，冻结包里位于 `_internal/qml_kit`，相对路径与源码树一致。
4. 组件不读应用专属的 context 属性（`app` / `bridge` 之类），只通过自身 property 接收外部数据；主题用 `theme` 即可。
