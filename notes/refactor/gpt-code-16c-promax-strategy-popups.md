### 文件: pro_max/qml/PreviewStrategyPanel.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v
    readonly property var f: ui.f

    clip: true

    contentWidth: availableWidth

    leftPadding: theme.sp3
    rightPadding: theme.sp3
    topPadding: theme.sp3
    bottomPadding: theme.sp3

    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    ScrollBar.vertical.policy: ScrollBar.AsNeeded

    palette.window: theme.surface
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.text: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.mid: theme.border
    palette.placeholderText: theme.textTertiary

    background: Rectangle {
        color: theme.surfaceSubtle
    }

    function scopeName(scope) {
        return ({
            "current": "当前分组",
            "selected": "勾选分组",
            "all": "全部分组",
            "same_asset": "同一表号"
        })[scope]
    }

    function applyValue(kind, scope) {
        const kvaMode = kind === "bill"
                        && root.f.capacity_basis === "transformer_kva"

        const editor = kind === "mult"
                       ? mult
                       : (kvaMode ? transformerKva : capacity)

        const clearing =
            kind === "bill" && !root.f.billing_enabled

        if (!clearing && !editor.acceptableInput) {
            root.dialogs.inform(
                "参数错误",
                kind === "mult"
                    ? "倍率范围：0.01～10000000，最多 4 位小数。"
                    : "容量范围：0～10000000，最多 2 位小数。"
            )
            return
        }

        if (scope === "selected"
                && (root.v.selectedCount || 0) === 0) {
            root.dialogs.inform(
                "提示",
                "没有选中任何分组"
            )
            return
        }

        const value = clearing
                    ? 0
                    : Number.fromLocaleString(
                          editor.locale,
                          editor.text
                      )

        if (!Number.isFinite(value)) {
            root.dialogs.inform("参数错误", "请输入有效数字")
            return
        }

        function commit() {
            root.b.applySetting(kind, scope, value)
        }

        if (scope === "current") {
            commit()
            return
        }

        let text = clearing
                 ? "清除容量设置"
                 : (kind === "mult" ? "倍率 " : "容量值 ")
                   + value

        text += "，应用至" + scopeName(scope) + "？"

        if (scope === "all")
            text += "\n将清除该参数的所有专属覆盖。"

        if (scope === "same_asset")
            text += "\n表号：" + (root.v.asset || "")

        root.dialogs.confirm(
            "批量设置",
            text,
            commit
        )
    }

    function syncEditors() {
        if (!root.b.active)
            return

        if (!mult.activeFocus) {
            mult.text = Number(
                root.v.multiplier || 1
            ).toLocaleString(mult.locale, "f", 4)
        }

        if (!capacity.activeFocus) {
            capacity.text = Number(
                root.f.capacity_value || 0
            ).toLocaleString(capacity.locale, "f", 2)
        }

        if (!transformerKva.activeFocus) {
            transformerKva.text = Number(
                root.f.transformer_kva || 0
            ).toLocaleString(transformerKva.locale, "f", 2)
        }

        if (!powerFactor.activeFocus) {
            powerFactor.text = Number(
                root.f.power_factor || 0.9
            ).toLocaleString(powerFactor.locale, "f", 3)
        }
    }

    component SectionBox: GroupBox {
        id: section

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        padding: theme.sp3
        topPadding: theme.sp3
                    + sectionTitle.implicitHeight
                    + theme.sp3

        label: Label {
            id: sectionTitle

            x: section.leftPadding
            y: theme.sp3

            width: section.availableWidth

            text: section.title

            font.pixelSize: theme.fSectionTitle
            font.weight: Font.DemiBold

            color: theme.textPrimary

            textFormat: Text.PlainText
            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: theme.radiusPanel

            color: theme.surface

            border.width: 1
            border.color: theme.borderSubtle
        }
    }

    component PanelButton: Button {
        id: control

        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 1

        implicitHeight: theme.controlHeight

        leftPadding: theme.sp2
        rightPadding: theme.sp2
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true

        font.pixelSize: theme.fControl

        contentItem: Text {
            text: control.text

            font: control.font

            color: {
                if (!control.enabled)
                    return theme.textDisabled

                if (control.highlighted)
                    return theme.onAccent

                if (control.flat)
                    return theme.textSecondary

                return theme.textPrimary
            }

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            textFormat: Text.PlainText
            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!control.enabled) {
                    return control.flat
                        ? theme.transparent
                        : theme.disabledBg
                }

                if (control.highlighted) {
                    if (control.down)
                        return theme.accentPressed

                    if (control.hovered)
                        return theme.accentHover

                    return theme.accent
                }

                if (control.down)
                    return theme.surfacePressed

                if (control.hovered)
                    return theme.surfaceHover

                return control.flat
                    ? theme.transparent
                    : theme.surfaceRaised
            }

            border.width: control.visualFocus ? 2 : 1

            border.color: {
                if (control.visualFocus)
                    return theme.focus

                if (control.flat || control.highlighted)
                    return theme.transparent

                if (!control.enabled)
                    return theme.borderSubtle

                return control.hovered
                    ? theme.borderStrong
                    : theme.border
            }
        }
    }

    component PanelComboBox: ComboBox {
        id: control

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.controlHeight

        hoverEnabled: true

        font.pixelSize: theme.fControl

        palette.buttonText: theme.textPrimary
        palette.text: theme.textPrimary
        palette.button: theme.surfaceRaised
        palette.base: theme.surface
        palette.highlight: theme.selection
        palette.highlightedText: theme.textPrimary

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!control.enabled)
                    return theme.disabledBg

                if (control.down)
                    return theme.surfacePressed

                if (control.hovered)
                    return theme.surfaceHover

                return theme.surfaceInput
            }

            border.width: control.visualFocus ? 2 : 1

            border.color: {
                if (control.visualFocus)
                    return theme.focus

                if (control.popup.visible)
                    return theme.accent

                return control.hovered
                    ? theme.borderStrong
                    : theme.border
            }
        }
    }

    component ValueField: TextField {
        id: control

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.inputHeight

        locale: Qt.locale("C")

        leftPadding: theme.sp3
        rightPadding: theme.sp3
        topPadding: 0
        bottomPadding: 0

        selectByMouse: true
        hoverEnabled: true

        inputMethodHints: Qt.ImhFormattedNumbersOnly

        font.pixelSize: theme.fControl

        color: readOnly
               ? theme.textSecondary
               : theme.textPrimary

        placeholderTextColor: theme.textTertiary

        selectionColor: theme.accent
        selectedTextColor: theme.onAccent

        verticalAlignment: TextInput.AlignVCenter

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!control.enabled || control.readOnly)
                    return theme.disabledBg

                return theme.surfaceInput
            }

            border.width: 1

            border.color: {
                if (!control.enabled || control.readOnly)
                    return theme.borderSubtle

                if (control.activeFocus)
                    return theme.accent

                return control.hovered
                    ? theme.borderStrong
                    : theme.border
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                anchors.leftMargin: theme.radiusCtl
                anchors.rightMargin: theme.radiusCtl

                height: 2

                radius: 1

                visible: control.activeFocus
                         && control.enabled
                         && !control.readOnly

                color: theme.accent
            }
        }
    }

    component HintLabel: Label {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        font.pixelSize: theme.fCaption

        color: theme.textSecondary

        textFormat: Text.PlainText
        wrapMode: Text.Wrap

        lineHeight: 1.15
    }

    component NoticeLabel: Label {
        id: notice

        property bool warning: false

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        leftPadding: theme.sp3
        rightPadding: theme.sp3
        topPadding: theme.sp2
        bottomPadding: theme.sp2

        font.pixelSize: theme.fCaption

        color: warning
               ? theme.danger
               : theme.textSecondary

        textFormat: Text.PlainText
        wrapMode: Text.Wrap

        lineHeight: 1.15

        background: Rectangle {
            radius: theme.radiusCtl

            color: notice.warning
                   ? theme.dangerBg
                   : theme.surfaceSubtle

            border.width: 1

            border.color: notice.warning
                          ? theme.transparent
                          : theme.borderSubtle
        }
    }

    component ScopeButtons: GridLayout {
        id: scopeButtons

        required property string kind

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        columns: 2

        uniformCellWidths: true

        columnSpacing: theme.sp2
        rowSpacing: theme.sp2

        Repeater {
            model: [
                {
                    key: "current",
                    label: "应用至当前"
                },
                {
                    key: "selected",
                    label: "应用至勾选"
                },
                {
                    key: "all",
                    label: "应用至全部"
                },
                {
                    key: "same_asset",
                    label: "应用至同表号"
                }
            ]

            delegate: PanelButton {
                required property var modelData

                text: modelData.label

                highlighted: modelData.key === "current"

                enabled: !root.b.busy

                onClicked: root.applyValue(
                    scopeButtons.kind,
                    modelData.key
                )
            }
        }

        PanelButton {
            text: "↶ 撤销"

            flat: true

            enabled: !root.b.busy && (
                scopeButtons.kind === "mult"
                    ? Boolean(root.v.canUndoMult)
                    : Boolean(root.v.canUndoBill)
            )

            onClicked: root.b.history(
                scopeButtons.kind, false
            )
        }

        PanelButton {
            text: "↷ 重做"

            flat: true

            enabled: !root.b.busy && (
                scopeButtons.kind === "mult"
                    ? Boolean(root.v.canRedoMult)
                    : Boolean(root.v.canRedoBill)
            )

            onClicked: root.b.history(
                scopeButtons.kind, true
            )
        }
    }

    ColumnLayout {
        width: root.availableWidth

        spacing: theme.sp3

        SectionBox {
            title: "省份与策略"

            ColumnLayout {
                anchors.fill: parent

                spacing: theme.sp2

                PanelComboBox {
                    id: province

                    model: root.b.provinces

                    currentIndex: {
                        const name =
                            root.f.province_name || "无"

                        return Math.max(
                            0,
                            root.b.provinces.indexOf(name)
                        )
                    }

                    onActivated: root.b.setProvince(currentText)
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    spacing: theme.sp2

                    PanelButton {
                        text: "管理策略"

                        enabled: root.b.capabilities.strategyManager

                        onClicked: root.b.invoke("strategy")
                    }

                    PanelButton {
                        text: "专业模式"

                        enabled: root.b.capabilities.professional

                        onClicked: root.b.invoke("professional")
                    }
                }

                NoticeLabel {
                    visible: !root.b.capabilities.fullRender

                    text: "完整策略与容量线绘制需要接入 Ultra 渲染适配器。"
                }
            }
        }

        SectionBox {
            title: "倍率设置"

            ColumnLayout {
                anchors.fill: parent

                spacing: theme.sp2

                HintLabel {
                    text: "全局倍率："
                          + (root.v.globalMultiplier || 1)
                }

                ValueField {
                    id: mult

                    validator: DoubleValidator {
                        bottom: 0.01
                        top: 10000000.0
                        decimals: 4

                        locale: "C"

                        notation: DoubleValidator.StandardNotation
                    }

                    color: root.v.customMult
                           ? theme.accent
                           : theme.textPrimary

                    onAccepted: root.applyValue(
                        "mult", "current"
                    )
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    spacing: theme.sp2

                    Repeater {
                        model: [1, 10, 100]

                        delegate: PanelButton {
                            required property int modelData

                            text: modelData + "倍"

                            onClicked: {
                                mult.text = Number(
                                    modelData
                                ).toLocaleString(
                                    mult.locale, "f", 4
                                )
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1

                    Layout.topMargin: theme.sp1
                    Layout.bottomMargin: theme.sp1

                    color: theme.borderSubtle
                }

                ScopeButtons {
                    kind: "mult"
                }

                NoticeLabel {
                    visible: Boolean(root.v.customMult)

                    warning: true

                    text: "当前分组使用专属倍率"
                }
            }
        }

        SectionBox {
            title: "计费容量线"

            ColumnLayout {
                anchors.fill: parent

                spacing: theme.sp2

                CheckBox {
                    id: billEnabled

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    implicitHeight: Math.max(
                        theme.controlHeight,
                        implicitContentHeight
                    )

                    leftPadding: 0
                    rightPadding: 0
                    topPadding: 0
                    bottomPadding: 0

                    spacing: theme.sp2

                    hoverEnabled: true

                    font.pixelSize: theme.fControl

                    text: "启用容量线（仅控制编辑权限）"

                    checked: Boolean(root.f.billing_enabled)

                    palette.highlight: theme.accent
                    palette.highlightedText: theme.onAccent
                    palette.button: theme.surfaceInput
                    palette.buttonText: theme.textPrimary
                    palette.mid: theme.borderStrong

                    contentItem: Text {
                        text: billEnabled.text

                        font: billEnabled.font

                        color: billEnabled.enabled
                               ? theme.textPrimary
                               : theme.textDisabled

                        leftPadding: billEnabled.indicator.width
                                     + billEnabled.spacing

                        verticalAlignment: Text.AlignVCenter

                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                    }

                    onToggled: {
                        if (
                            checked
                            !== Boolean(root.f.billing_enabled)
                        ) {
                            root.b.setField(
                                "billing_enabled", checked
                            )
                        }
                    }
                }

                PanelComboBox {
                    id: capacityBasis

                    model: [
                        {
                            text: "容量线单位：有功功率 kW",
                            value: "active_kw"
                        },
                        {
                            text: "容量线单位：变压器容量 kVA",
                            value: "transformer_kva"
                        }
                    ]

                    textRole: "text"

                    currentIndex:
                        root.f.capacity_basis === "transformer_kva"
                        ? 1 : 0

                    onActivated: function(index) {
                        root.b.setField(
                            "capacity_basis",
                            model[index].value
                        )
                    }
                }

                ValueField {
                    id: capacity

                    visible:
                        root.f.capacity_basis !== "transformer_kva"

                    readOnly: !billEnabled.checked

                    placeholderText: "容量值"

                    validator: DoubleValidator {
                        bottom: 0.0
                        top: 10000000.0
                        decimals: 2

                        locale: "C"

                        notation: DoubleValidator.StandardNotation
                    }

                    color: root.v.customBill
                           ? theme.accent
                           : readOnly
                             ? theme.textSecondary
                             : theme.textPrimary

                    onEditingFinished: {
                        if (acceptableInput && !readOnly) {
                            root.b.setField(
                                "capacity_value",
                                Number.fromLocaleString(
                                    locale,
                                    text
                                )
                            )
                        }
                    }

                    onAccepted: root.applyValue(
                        "bill", "current"
                    )
                }

                ValueField {
                    id: transformerKva

                    visible:
                        root.f.capacity_basis === "transformer_kva"

                    readOnly: !billEnabled.checked

                    placeholderText: "变压器容量 (kVA)"

                    validator: DoubleValidator {
                        bottom: 0.0
                        top: 10000000.0
                        decimals: 2

                        locale: "C"

                        notation: DoubleValidator.StandardNotation
                    }

                    onEditingFinished: {
                        if (acceptableInput && !readOnly) {
                            root.b.setField(
                                "transformer_kva",
                                Number.fromLocaleString(
                                    locale,
                                    text
                                )
                            )
                        }
                    }
                }

                ValueField {
                    id: powerFactor

                    visible:
                        root.f.capacity_basis === "transformer_kva"

                    readOnly: !billEnabled.checked

                    placeholderText: "功率因数 (0.01–1)"

                    validator: DoubleValidator {
                        bottom: 0.01
                        top: 1.0
                        decimals: 3

                        locale: "C"

                        notation: DoubleValidator.StandardNotation
                    }

                    onEditingFinished: {
                        if (acceptableInput && !readOnly) {
                            root.b.setField(
                                "power_factor",
                                Number.fromLocaleString(
                                    locale,
                                    text
                                )
                            )
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1

                    Layout.topMargin: theme.sp1
                    Layout.bottomMargin: theme.sp1

                    color: theme.borderSubtle
                }

                ScopeButtons {
                    kind: "bill"
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1

                    Layout.topMargin: theme.sp1
                    Layout.bottomMargin: theme.sp1

                    color: theme.borderSubtle
                }

                PanelButton {
                    id: demand

                    text: "一键最大需量"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "将分组的当月最大需量（负荷峰值）设为计费容量线"

                    enabled: root.b.capabilities.demand
                             && !root.b.busy

                    onClicked: demandMenu.popup()

                    Menu {
                        id: demandMenu

                        y: demand.height

                        width: demand.width

                        padding: theme.sp1

                        font.pixelSize: theme.fControl

                        palette.window: theme.surfaceRaised
                        palette.windowText: theme.textPrimary
                        palette.buttonText: theme.textPrimary
                        palette.text: theme.textPrimary
                        palette.highlight: theme.selection
                        palette.highlightedText: theme.textPrimary

                        background: Rectangle {
                            radius: theme.radiusMenu

                            color: theme.surfaceRaised

                            border.width: 1
                            border.color: theme.border
                        }

                        MenuItem {
                            id: demandCurrent

                            implicitHeight: theme.rowHeight

                            text: "应用至当前分组"

                            font.pixelSize: theme.fControl

                            background: Rectangle {
                                radius: theme.radiusCtl

                                color: demandCurrent.down
                                       ? theme.surfacePressed
                                       : demandCurrent.highlighted
                                         ? theme.surfaceHover
                                         : theme.transparent
                            }

                            onTriggered: root.b.maxDemand(
                                "current"
                            )
                        }

                        MenuItem {
                            id: demandSelected

                            implicitHeight: theme.rowHeight

                            text: "应用至勾选分组"

                            font.pixelSize: theme.fControl

                            background: Rectangle {
                                radius: theme.radiusCtl

                                color: demandSelected.down
                                       ? theme.surfacePressed
                                       : demandSelected.highlighted
                                         ? theme.surfaceHover
                                         : theme.transparent
                            }

                            onTriggered: root.b.maxDemand(
                                "selected"
                            )
                        }

                        MenuItem {
                            id: demandAll

                            implicitHeight: theme.rowHeight

                            text: "应用至全部分组"

                            font.pixelSize: theme.fControl

                            background: Rectangle {
                                radius: theme.radiusCtl

                                color: demandAll.down
                                       ? theme.surfacePressed
                                       : demandAll.highlighted
                                         ? theme.surfaceHover
                                         : theme.transparent
                            }

                            onTriggered: root.b.maxDemand(
                                "all"
                            )
                        }
                    }
                }

                NoticeLabel {
                    visible: !root.b.capabilities.demand

                    text: "需接入原滑动窗口需量算法"
                }

                NoticeLabel {
                    visible: Boolean(root.v.customBill)

                    warning: true

                    text: "当前分组使用专属容量"
                }
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: theme.sp2
        }
    }

    Connections {
        target: root.b

        function onViewChanged() {
            root.syncEditors()
        }
    }
}
```

### 文件: pro_max/qml/PreviewPopups.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native

Item {
    id: root

    required property var ui

    readonly property var b: ui.b

    readonly property bool modalOpen:
        info.visible
        || question.visible
        || textInput.visible
        || assets.visible
        || saveFile.visible
        || openTemplate.visible
        || folder.visible
        || colorDialog.visible

    property var questionCallback: null
    property var inputCallback: null

    property string saveKind: ""
    property string templateName: ""
    property string colorField: ""

    property var assetSelection: ({})

    function inform(title, message) {
        info.title = title
        infoText.text = message
        info.open()
    }

    function confirm(title, message, callback) {
        question.title = title
        questionText.text = message

        questionCallback = callback
        question.open()
    }

    function askText(title, prompt, initial, callback) {
        textInput.title = title
        promptLabel.text = prompt

        editor.text = initial || ""
        inputCallback = callback

        textInput.open()

        Qt.callLater(function() {
            editor.forceActiveFocus()
            editor.selectAll()
        })
    }

    function selectAssets() {
        const list = root.ui.v.assets || []

        if (!list.length) {
            inform("提示", "没有识别到任何表号")
            return
        }

        assetSelection = ({})
        assets.open()
    }

    function chooseFolder() {
        const path = ui.f.output_dir || ""

        if (path)
            folder.currentFolder = ui.host.fileUrl(path)

        folder.open()
    }

    function pickColor(field, current) {
        colorField = field
        colorDialog.selectedColor = current
        colorDialog.open()
    }

    function saveChart(kind) {
        saveKind = kind

        const mapping = {
            "png": ["保存图片", "PNG 图片 (*.png)", "图表.png"],
            "svg": ["保存矢量图", "SVG 文件 (*.svg)", "图表.svg"],
            "pdf": ["保存矢量图", "PDF 文件 (*.pdf)", "图表.pdf"],
            "csv": ["导出图表数据", "CSV 文件 (*.csv)", "负荷数据.csv"],
            "xlsx": ["导出中间宽表", "Excel 文件 (*.xlsx)", "中间宽表.xlsx"]
        }

        const entry = mapping[kind]

        if (!entry)
            return

        saveFile.title = entry[0]
        saveFile.nameFilters = [entry[1]]
        saveFile.defaultSuffix = kind

        const dir = root.ui.f.output_dir || ""

        if (dir) {
            saveFile.currentFolder = ui.host.fileUrl(dir)

            saveFile.selectedFile = ui.host.fileUrl(
                dir + "/" + entry[2]
            )
        }

        saveFile.open()
    }

    function saveTemplateFile(name) {
        templateName = name
        saveKind = "template"

        saveFile.title = "导出参数模板"
        saveFile.nameFilters = ["JSON 文件 (*.json)"]
        saveFile.defaultSuffix = "json"

        const dir = root.ui.f.output_dir || ""

        if (dir) {
            saveFile.currentFolder = ui.host.fileUrl(dir)

            const safeName = name.replace(
                /[<>:"/\\|?*]/g, "_"
            )

            saveFile.selectedFile = ui.host.fileUrl(
                dir + "/" + safeName + ".json"
            )
        }

        saveFile.open()
    }

    function importTemplate() {
        openTemplate.open()
    }

    function dismissAll() {
        questionCallback = null
        inputCallback = null

        info.close()
        question.close()
        textInput.close()
        assets.close()

        saveFile.close()
        openTemplate.close()
        folder.close()
        colorDialog.close()

        toast.close()
    }

    component DialogActionButton: Button {
        id: control

        implicitWidth: Math.max(
            88,
            implicitContentWidth
            + leftPadding
            + rightPadding
        )

        implicitHeight: theme.controlHeight

        leftPadding: theme.sp4
        rightPadding: theme.sp4
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true

        font.pixelSize: theme.fControl

        highlighted:
            DialogButtonBox.buttonRole === DialogButtonBox.AcceptRole
            || DialogButtonBox.buttonRole === DialogButtonBox.YesRole

        contentItem: Text {
            text: control.text

            font: control.font

            color: {
                if (!control.enabled)
                    return theme.textDisabled

                return control.highlighted
                    ? theme.onAccent
                    : theme.textPrimary
            }

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            textFormat: Text.PlainText
            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!control.enabled)
                    return theme.disabledBg

                if (control.highlighted) {
                    if (control.down)
                        return theme.accentPressed

                    if (control.hovered)
                        return theme.accentHover

                    return theme.accent
                }

                if (control.down)
                    return theme.surfacePressed

                if (control.hovered)
                    return theme.surfaceHover

                return theme.surfaceRaised
            }

            border.width: control.visualFocus ? 2 : 1

            border.color: {
                if (control.visualFocus)
                    return theme.focus

                if (control.highlighted)
                    return theme.transparent

                if (!control.enabled)
                    return theme.borderSubtle

                return control.hovered
                    ? theme.borderStrong
                    : theme.border
            }
        }
    }

    component FluentDialog: Dialog {
        id: control

        property int targetWidth: 460
        property int targetHeightLimit: 520

        readonly property real horizontalMargin:
            root.ui.width < 600
            ? theme.sp3
            : theme.sp5

        readonly property real verticalMargin:
            root.ui.height < 500
            ? theme.sp3
            : theme.sp5

        readonly property real heightLimit: Math.max(
            0,
            Math.min(
                targetHeightLimit,
                root.ui.height - verticalMargin * 2
            )
        )

        parent: Overlay.overlay

        anchors.centerIn: parent

        modal: true
        focus: true

        width: Math.max(
            0,
            Math.min(
                targetWidth,
                root.ui.width - horizontalMargin * 2
            )
        )

        height: Math.min(
            heightLimit,
            implicitHeight
        )

        leftPadding: theme.sp5
        rightPadding: theme.sp5
        topPadding: theme.sp2
        bottomPadding: theme.sp5

        spacing: 0

        font.pixelSize: theme.fBody

        palette.window: theme.surfaceRaised
        palette.windowText: theme.textPrimary
        palette.base: theme.surfaceInput
        palette.text: theme.textPrimary
        palette.button: theme.surfaceRaised
        palette.buttonText: theme.textPrimary
        palette.highlight: theme.accent
        palette.highlightedText: theme.onAccent
        palette.mid: theme.border
        palette.placeholderText: theme.textTertiary

        background: Rectangle {
            radius: theme.radiusPanel

            color: theme.surfaceRaised

            border.width: 1
            border.color: theme.border
        }

        header: Label {
            leftPadding: theme.sp5
            rightPadding: theme.sp5
            topPadding: theme.sp5
            bottomPadding: theme.sp2

            text: control.title

            visible: text.length > 0

            font.pixelSize: theme.fDialogTitle
            font.weight: Font.DemiBold

            color: theme.textPrimary

            textFormat: Text.PlainText
            wrapMode: Text.Wrap

            maximumLineCount: 3
            elide: Text.ElideRight

            verticalAlignment: Text.AlignVCenter
        }

        footer: DialogButtonBox {
            id: buttonBox

            alignment: Qt.AlignRight | Qt.AlignVCenter

            leftPadding: theme.sp5
            rightPadding: theme.sp5
            topPadding: theme.sp3
            bottomPadding: theme.sp3

            spacing: theme.sp2

            delegate: DialogActionButton {}

            background: Rectangle {
                radius: theme.radiusPanel

                topLeftRadius: 0
                topRightRadius: 0

                color: theme.surfaceSubtle

                border.width: 1
                border.color: theme.borderSubtle

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top

                    height: 1

                    color: theme.borderSubtle
                }
            }
        }
    }

    component DialogTextField: TextField {
        id: control

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.inputHeight

        leftPadding: theme.sp3
        rightPadding: theme.sp3
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true

        selectByMouse: true

        font.pixelSize: theme.fControl

        color: enabled
               ? theme.textPrimary
               : theme.textDisabled

        placeholderTextColor: theme.textTertiary

        selectionColor: theme.accent
        selectedTextColor: theme.onAccent

        verticalAlignment: TextInput.AlignVCenter

        background: Rectangle {
            radius: theme.radiusCtl

            color: control.enabled
                   ? theme.surfaceInput
                   : theme.disabledBg

            border.width: 1

            border.color: {
                if (!control.enabled)
                    return theme.borderSubtle

                if (control.activeFocus)
                    return theme.accent

                return control.hovered
                    ? theme.borderStrong
                    : theme.border
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                anchors.leftMargin: theme.radiusCtl
                anchors.rightMargin: theme.radiusCtl

                height: 2

                radius: 1

                visible: control.activeFocus && control.enabled

                color: theme.accent
            }
        }
    }

    Connections {
        target: root.b

        function onMessage(title, message) {
            root.inform(title, message)
        }

        function onNotify(text, level) {
            toastLabel.text = text
            toast.level = level

            toast.open()
            toastTimer.restart()
        }

        function onInstallHolidayRequested() {
            root.inform(
                "安装节假日依赖",
                "请在当前 Python 环境安装 chinesecalendar 后重新启动。\n\n"
                + "python -m pip install chinesecalendar"
            )
        }
    }

    FluentDialog {
        id: info

        targetWidth: 720
        targetHeightLimit: 520

        standardButtons: Dialog.Ok

        contentItem: ScrollView {
            id: infoScroll

            clip: true

            contentWidth: availableWidth

            implicitHeight: Math.max(
                theme.controlHeight,
                infoText.contentHeight
                + infoText.topPadding
                + infoText.bottomPadding
            )

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            TextArea {
                id: infoText

                width: infoScroll.availableWidth

                leftPadding: 0
                rightPadding: theme.sp3
                topPadding: theme.sp1
                bottomPadding: theme.sp1

                readOnly: true
                selectByMouse: true

                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap

                font.pixelSize: theme.fBody

                color: theme.textPrimary

                selectionColor: theme.accent
                selectedTextColor: theme.onAccent

                background: null
            }
        }
    }

    FluentDialog {
        id: question

        targetWidth: 460
        targetHeightLimit: 520

        standardButtons: Dialog.Yes | Dialog.No

        contentItem: ScrollView {
            id: questionScroll

            clip: true

            contentWidth: availableWidth

            contentHeight: questionText.implicitHeight

            implicitHeight: Math.max(
                theme.controlHeight,
                questionText.implicitHeight
            )

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            Label {
                id: questionText

                width: questionScroll.availableWidth

                rightPadding: theme.sp3

                topPadding: theme.sp1
                bottomPadding: theme.sp1

                font.pixelSize: theme.fBody

                color: theme.textPrimary

                textFormat: Text.PlainText
                wrapMode: Text.Wrap

                lineHeight: 1.2
            }
        }

        onAccepted: {
            const callback = root.questionCallback
            root.questionCallback = null

            if (callback && root.b.active)
                callback()
        }

        onRejected: root.questionCallback = null
    }

    FluentDialog {
        id: textInput

        targetWidth: 440
        targetHeightLimit: 520

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            spacing: theme.sp3

            ScrollView {
                id: promptScroll

                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 0

                Layout.preferredHeight: promptLabel.implicitHeight

                clip: true

                contentWidth: availableWidth
                contentHeight: promptLabel.implicitHeight

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical.policy: ScrollBar.AsNeeded

                Label {
                    id: promptLabel

                    width: promptScroll.availableWidth

                    rightPadding: theme.sp3

                    font.pixelSize: theme.fBody

                    color: theme.textPrimary

                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap

                    lineHeight: 1.2
                }
            }

            DialogTextField {
                id: editor

                onAccepted: {
                    if (text.trim())
                        textInput.accept()
                }
            }
        }

        onAccepted: {
            const callback = root.inputCallback
            root.inputCallback = null

            const value = editor.text.trim()

            if (callback && value && root.b.active)
                callback(value)
        }

        onRejected: root.inputCallback = null
    }

    FluentDialog {
        id: assets

        title: "按表号多选"

        targetWidth: 430
        targetHeightLimit: 550

        height: heightLimit

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            spacing: theme.sp3

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: "勾选表号，将其追加到当前已勾选分组。"

                font.pixelSize: theme.fBody

                color: theme.textSecondary

                textFormat: Text.PlainText
                wrapMode: Text.Wrap

                lineHeight: 1.15
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 0

                radius: theme.radiusCtl

                color: theme.surfaceInput

                border.width: 1
                border.color: theme.border

                ListView {
                    id: assetList

                    anchors.fill: parent
                    anchors.margins: theme.sp1

                    clip: true

                    spacing: theme.sp1

                    boundsBehavior: Flickable.StopAtBounds

                    model: root.ui.v.assets || []

                    ScrollBar.vertical: ScrollBar {
                        id: assetScrollBar

                        policy: ScrollBar.AsNeeded
                    }

                    delegate: CheckBox {
                        id: assetCheck

                        required property string modelData

                        width: Math.max(
                            0,
                            ListView.view.width
                            - (assetScrollBar.visible
                               ? assetScrollBar.width
                               : 0)
                        )

                        implicitHeight: Math.max(
                            theme.rowHeight,
                            implicitContentHeight
                            + topPadding
                            + bottomPadding
                        )

                        leftPadding: theme.sp2
                        rightPadding: theme.sp2
                        topPadding: theme.sp1
                        bottomPadding: theme.sp1

                        spacing: theme.sp2

                        hoverEnabled: true

                        font.pixelSize: theme.fControl

                        text: modelData

                        checked: Boolean(
                            root.assetSelection[
                                "asset:" + modelData
                            ]
                        )

                        palette.highlight: theme.accent
                        palette.highlightedText: theme.onAccent
                        palette.button: theme.surfaceInput
                        palette.buttonText: theme.textPrimary
                        palette.mid: theme.borderStrong

                        contentItem: Text {
                            text: assetCheck.text

                            font: assetCheck.font

                            color: assetCheck.enabled
                                   ? theme.textPrimary
                                   : theme.textDisabled

                            leftPadding: assetCheck.indicator.width
                                         + assetCheck.spacing

                            verticalAlignment: Text.AlignVCenter

                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                        }

                        background: Rectangle {
                            radius: theme.radiusCtl

                            color: {
                                if (assetCheck.down)
                                    return theme.surfacePressed

                                if (assetCheck.checked) {
                                    return assetCheck.hovered
                                        ? theme.selectionHover
                                        : theme.selection
                                }

                                return assetCheck.hovered
                                    ? theme.surfaceHover
                                    : theme.transparent
                            }

                            border.width: assetCheck.visualFocus
                                          ? 2
                                          : 0

                            border.color: assetCheck.visualFocus
                                          ? theme.focus
                                          : theme.transparent
                        }

                        onClicked: {
                            const next = Object.assign(
                                {},
                                root.assetSelection
                            )

                            const key = "asset:" + modelData

                            if (checked)
                                next[key] = modelData
                            else
                                delete next[key]

                            root.assetSelection = next
                        }
                    }
                }
            }
        }

        onAccepted: {
            root.b.addAssets(
                Object.values(root.assetSelection)
            )
        }
    }

    Native.FileDialog {
        id: saveFile

        fileMode: Native.FileDialog.SaveFile

        onAccepted: {
            const path = root.ui.host.localPath(selectedFile)

            if (!path || !root.b.active)
                return

            if (root.saveKind === "template") {
                root.b.exportTemplate(
                    root.templateName,
                    path
                )
            } else {
                root.b.exportFile(root.saveKind, path)
            }
        }
    }

    Native.FileDialog {
        id: openTemplate

        title: "导入参数模板"

        fileMode: Native.FileDialog.OpenFile

        nameFilters: ["JSON 文件 (*.json)"]

        onAccepted: {
            const path = root.ui.host.localPath(selectedFile)

            if (!path)
                return

            const fileName = path.replace(
                /^.*[\\/]/, ""
            ).replace(/\.json$/i, "")

            root.askText(
                "导入模板",
                "请输入模板名称",
                fileName,
                function(name) {
                    root.b.importTemplate(path, name)
                }
            )
        }
    }

    Native.FolderDialog {
        id: folder

        title: "选择输出目录"

        onAccepted: {
            if (root.b.active) {
                root.b.setOutputDir(
                    root.ui.host.localPath(selectedFolder)
                )
            }
        }
    }

    Native.ColorDialog {
        id: colorDialog

        title: "选择曲线颜色"

        onAccepted: {
            if (!root.b.active)
                return

            root.b.setField(
                root.colorField,
                selectedColor.toString()
            )
        }
    }

    Popup {
        id: toast

        property var level: ""

        readonly property bool isError:
            level === "error"

        readonly property bool isWarning:
            level === "warning"

        readonly property color statusColor:
            isError
            ? theme.danger
            : isWarning
              ? theme.warn
              : theme.accent

        parent: Overlay.overlay

        modal: false
        focus: false

        width: Math.max(
            0,
            Math.min(
                toastLabel.implicitWidth
                + leftPadding
                + rightPadding,
                640,
                root.ui.width - theme.sp5 * 2
            )
        )

        x: parent
           ? Math.round((parent.width - width) / 2)
           : 0

        y: parent
           ? Math.max(
                 theme.sp3,
                 parent.height - height - 72
             )
           : 0

        leftPadding: theme.sp5
        rightPadding: theme.sp4
        topPadding: theme.sp3
        bottomPadding: theme.sp3

        closePolicy: Popup.NoAutoClose

        background: Rectangle {
            radius: theme.radiusPanel

            color: theme.surfaceRaised

            border.width: 1
            border.color: theme.border

            Rectangle {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter

                anchors.leftMargin: theme.sp2

                width: 3

                height: Math.max(
                    0,
                    parent.height - theme.sp3 * 2
                )

                radius: 1.5

                color: toast.statusColor
            }
        }

        contentItem: Label {
            id: toastLabel

            font.pixelSize: theme.fBody

            color: toast.isError
                   ? theme.danger
                   : toast.isWarning
                     ? theme.warn
                     : theme.textPrimary

            wrapMode: Text.Wrap
            textFormat: Text.PlainText

            verticalAlignment: Text.AlignVCenter

            lineHeight: 1.15
        }

        Timer {
            id: toastTimer

            interval: 2400
            repeat: false

            onTriggered: toast.close()
        }
    }
}
```

### 改了什么 / 接口保持

- **策略面板**：三组独立 Fluent 卡片，统一细边框、圆角、留白及标题层级。
- **操作层级**：当前应用使用强调色，批量应用使用次级按钮，撤销和重做使用轻量按钮。
- **输入控件**：统一输入框、下拉框、焦点状态、只读状态及禁用状态。
- **弹层**：统一标题、正文、底部分隔线和标准操作按钮，长消息支持滚动。
- **表号多选**：增加悬停、选中背景和键盘焦点反馈；Toast 区分普通、警告和错误状态。
- **接口保持**：保留全部指定属性、内部 ID、`modalOpen`、原生文件弹窗、回调及后端调用。
- **文案保持**：保留原按钮文字、提示文字和参数校验规则，不新增业务接口或依赖。
- **验证说明**：以上为完整替换源码，未在实际 PySide6 6.11 工程中运行 sweep 或截图验证。