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

    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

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

    component ScopeButtons: GridLayout {
        id: scopeButtons

        required property string kind

        Layout.fillWidth: true

        columns: 2
        columnSpacing: 6
        rowSpacing: 6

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

            delegate: Button {
                implicitHeight: theme.ctlMd
                required property var modelData

                Layout.fillWidth: true

                text: modelData.label

                enabled: !root.b.busy

                onClicked: root.applyValue(
                    scopeButtons.kind,
                    modelData.key
                )
            }
        }

        Button {
            implicitHeight: theme.ctlMd
            Layout.fillWidth: true

            text: "↶ 撤销"

            enabled: !root.b.busy && (
                scopeButtons.kind === "mult"
                    ? Boolean(root.v.canUndoMult)
                    : Boolean(root.v.canUndoBill)
            )

            onClicked: root.b.history(
                scopeButtons.kind, false
            )
        }

        Button {
            implicitHeight: theme.ctlMd
            Layout.fillWidth: true

            text: "↷ 重做"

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

        spacing: 10

        GroupBox {
            title: "省份与策略"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                ComboBox {
                    id: province

                    Layout.fillWidth: true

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

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "管理策略"

                        enabled: root.b.capabilities.strategyManager

                        onClicked: root.b.invoke("strategy")
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "专业模式"

                        enabled: root.b.capabilities.professional

                        onClicked: root.b.invoke("professional")
                    }
                }

                Label {
                    visible: !root.b.capabilities.fullRender

                    Layout.fillWidth: true

                    text: "完整策略与容量线绘制需要接入 Ultra 渲染适配器。"

                    color: root.ui.muted
                    wrapMode: Text.Wrap
                }
            }
        }

        GroupBox {
            title: "倍率设置"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent
                spacing: 8

                Label {
                    text: "全局倍率："
                          + (root.v.globalMultiplier || 1)

                    color: root.ui.muted
                }

                TextField {
                    id: mult

                    Layout.fillWidth: true

                    property var locale: Qt.locale("C")

                    selectByMouse: true

                    inputMethodHints: Qt.ImhFormattedNumbersOnly

                    validator: DoubleValidator {
                        bottom: 0.01
                        top: 10000000.0
                        decimals: 4
                        locale: "C"

                        notation:
                            DoubleValidator.StandardNotation
                    }

                    color: root.v.customMult
                           ? root.ui.accent
                           : root.ui.fg

                    onAccepted: root.applyValue(
                        "mult", "current"
                    )
                }

                RowLayout {
                    Layout.fillWidth: true

                    Repeater {
                        model: [1, 10, 100]

                        delegate: Button {
                            implicitHeight: theme.ctlMd
                            required property int modelData

                            Layout.fillWidth: true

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

                ScopeButtons {
                    kind: "mult"
                }

                Label {
                    Layout.fillWidth: true

                    visible: Boolean(root.v.customMult)

                    text: "当前分组使用专属倍率"

                    color: root.ui.danger
                    wrapMode: Text.Wrap
                }
            }
        }

        GroupBox {
            title: "计费容量线"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent
                spacing: 8

                CheckBox {
                    implicitHeight: theme.ctlSm
                    id: billEnabled

                    Layout.fillWidth: true

                    text: "启用容量线（仅控制编辑权限）"

                    checked: Boolean(root.f.billing_enabled)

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

                ComboBox {
                    id: capacityBasis

                    Layout.fillWidth: true

                    model: [
                        { text: "容量线单位：有功功率 kW", value: "active_kw" },
                        { text: "容量线单位：变压器容量 kVA", value: "transformer_kva" }
                    ]

                    textRole: "text"

                    currentIndex:
                        root.f.capacity_basis === "transformer_kva" ? 1 : 0

                    onActivated: function(index) {
                        root.b.setField(
                            "capacity_basis",
                            model[index].value
                        )
                    }
                }

                TextField {
                    id: capacity

                    Layout.fillWidth: true

                    visible: root.f.capacity_basis !== "transformer_kva"

                    property var locale: Qt.locale("C")

                    readOnly: !billEnabled.checked

                    selectByMouse: true

                    placeholderText: "容量值"

                    inputMethodHints: Qt.ImhFormattedNumbersOnly

                    validator: DoubleValidator {
                        bottom: 0.0
                        top: 10000000.0
                        decimals: 2
                        locale: "C"

                        notation:
                            DoubleValidator.StandardNotation
                    }

                    color: root.v.customBill
                           ? root.ui.accent
                           : readOnly
                             ? root.ui.muted
                             : root.ui.fg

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

                TextField {
                    id: transformerKva

                    Layout.fillWidth: true

                    visible: root.f.capacity_basis === "transformer_kva"

                    property var locale: Qt.locale("C")

                    readOnly: !billEnabled.checked

                    selectByMouse: true

                    placeholderText: "变压器容量 (kVA)"

                    inputMethodHints: Qt.ImhFormattedNumbersOnly

                    validator: DoubleValidator {
                        bottom: 0.0
                        top: 10000000.0
                        decimals: 2
                        locale: "C"

                        notation:
                            DoubleValidator.StandardNotation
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

                TextField {
                    id: powerFactor

                    Layout.fillWidth: true

                    visible: root.f.capacity_basis === "transformer_kva"

                    property var locale: Qt.locale("C")

                    readOnly: !billEnabled.checked

                    selectByMouse: true

                    placeholderText: "功率因数 (0.01–1)"

                    inputMethodHints: Qt.ImhFormattedNumbersOnly

                    validator: DoubleValidator {
                        bottom: 0.01
                        top: 1.0
                        decimals: 3
                        locale: "C"

                        notation:
                            DoubleValidator.StandardNotation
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

                ScopeButtons {
                    kind: "bill"
                }

                Button {
                    implicitHeight: theme.ctlMd
                    id: demand

                    Layout.fillWidth: true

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

                        MenuItem {
                            text: "应用至当前分组"

                            onTriggered: root.b.maxDemand(
                                "current"
                            )
                        }

                        MenuItem {
                            text: "应用至勾选分组"

                            onTriggered: root.b.maxDemand(
                                "selected"
                            )
                        }

                        MenuItem {
                            text: "应用至全部分组"

                            onTriggered: root.b.maxDemand(
                                "all"
                            )
                        }
                    }
                }

                Label {
                    visible: !root.b.capabilities.demand

                    Layout.fillWidth: true

                    text: "需接入原滑动窗口需量算法"

                    color: root.ui.muted
                    wrapMode: Text.Wrap
                }

                Label {
                    visible: Boolean(root.v.customBill)

                    Layout.fillWidth: true

                    text: "当前分组使用专属容量"

                    color: root.ui.danger
                    wrapMode: Text.Wrap
                }
            }
        }

        Item {
            Layout.preferredHeight: 8
        }
    }

    Connections {
        target: root.b

        function onViewChanged() {
            root.syncEditors()
        }
    }
}
