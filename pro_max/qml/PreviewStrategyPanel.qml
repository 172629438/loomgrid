import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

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
            "current": qsTr("当前分组"),
            "selected": qsTr("勾选分组"),
            "all": qsTr("全部分组"),
            "same_asset": qsTr("同一表号")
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
                qsTr("参数错误"),
                kind === "mult"
                    ? qsTr("倍率范围：0.01～10000000，最多 4 位小数。")
                    : qsTr("容量范围：0～10000000，最多 2 位小数。")
            )
            return
        }

        if (scope === "selected"
                && (root.v.selectedCount || 0) === 0) {
            root.dialogs.inform(
                qsTr("提示"),
                qsTr("没有选中任何分组")
            )
            return
        }

        const value = clearing
                    ? 0
                    : Number.fromLocaleString(Qt.locale("C"),
                          editor.text
                      )

        if (!Number.isFinite(value)) {
            root.dialogs.inform(qsTr("参数错误"), qsTr("请输入有效数字"))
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
                 ? qsTr("清除容量设置")
                 : (kind === "mult" ? qsTr("倍率 ") : qsTr("容量值 "))
                   + value

        text += qsTr("，应用至") + scopeName(scope) + "？"

        if (scope === "all")
            text += qsTr("\n将清除该参数的所有专属覆盖。")

        if (scope === "same_asset")
            text += qsTr("\n表号：") + (root.v.asset || "")

        root.dialogs.confirm(
            qsTr("批量设置"),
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
            ).toLocaleString(Qt.locale("C"), "f", 4)
        }

        if (!capacity.activeFocus) {
            capacity.text = Number(
                root.f.capacity_value || 0
            ).toLocaleString(Qt.locale("C"), "f", 2)
        }

        if (!transformerKva.activeFocus) {
            transformerKva.text = Number(
                root.f.transformer_kva || 0
            ).toLocaleString(Qt.locale("C"), "f", 2)
        }

        if (!powerFactor.activeFocus) {
            powerFactor.text = Number(
                root.f.power_factor || 0.9
            ).toLocaleString(Qt.locale("C"), "f", 3)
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

    component PanelComboBox: LgCombo {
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

    component ValueField: LgTextField {
        id: control

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.inputHeight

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
                    label: qsTr("应用至当前")
                },
                {
                    key: "selected",
                    label: qsTr("应用至勾选")
                },
                {
                    key: "all",
                    label: qsTr("应用至全部")
                },
                {
                    key: "same_asset",
                    label: qsTr("应用至同表号")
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
            text: qsTr("↶ 撤销")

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
            text: qsTr("↷ 重做")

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
            title: qsTr("省份与策略")

            ColumnLayout {
                anchors.fill: parent

                spacing: theme.sp2

                PanelComboBox {
                    id: province

                    model: root.b.provinces

                    currentIndex: {
                        const name =
                            root.f.province_name || qsTr("无")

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
                        text: qsTr("管理策略")

                        enabled: root.b.capabilities.strategyManager

                        onClicked: root.b.invoke("strategy")
                    }

                    PanelButton {
                        text: qsTr("专业模式")

                        enabled: root.b.capabilities.professional

                        onClicked: root.b.invoke("professional")
                    }
                }

                NoticeLabel {
                    visible: !root.b.capabilities.fullRender

                    text: qsTr("完整策略与容量线绘制需要接入 Ultra 渲染适配器。")
                }
            }
        }

        SectionBox {
            title: qsTr("倍率设置")

            ColumnLayout {
                anchors.fill: parent

                spacing: theme.sp2

                HintLabel {
                    text: qsTr("全局倍率：")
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

                            text: modelData + qsTr("倍")

                            onClicked: {
                                mult.text = Number(
                                    modelData
                                ).toLocaleString(Qt.locale("C"), "f", 4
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

                    text: qsTr("当前分组使用专属倍率")
                }
            }
        }

        SectionBox {
            title: qsTr("计费容量线")

            ColumnLayout {
                anchors.fill: parent

                spacing: theme.sp2

                LgCheck {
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

                    text: qsTr("启用容量线（仅控制编辑权限）")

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
                            text: qsTr("容量线单位：有功功率 kW"),
                            value: "active_kw"
                        },
                        {
                            text: qsTr("容量线单位：变压器容量 kVA"),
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

                    placeholderText: qsTr("容量值")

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
                                Number.fromLocaleString(Qt.locale("C"),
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

                    placeholderText: qsTr("变压器容量 (kVA)")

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
                                Number.fromLocaleString(Qt.locale("C"),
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

                    placeholderText: qsTr("功率因数 (0.01–1)")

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
                                Number.fromLocaleString(Qt.locale("C"),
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

                    text: qsTr("一键最大需量")

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: qsTr("将分组的当月最大需量（负荷峰值）设为计费容量线")

                    enabled: root.b.capabilities.demand
                             && !root.b.busy

                    onClicked: demandMenu.popup()

                    LgMenu {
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

                        LgMenuItem {
                            id: demandCurrent

                            implicitHeight: theme.rowHeight

                            text: qsTr("应用至当前分组")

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

                        LgMenuItem {
                            id: demandSelected

                            implicitHeight: theme.rowHeight

                            text: qsTr("应用至勾选分组")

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

                        LgMenuItem {
                            id: demandAll

                            implicitHeight: theme.rowHeight

                            text: qsTr("应用至全部分组")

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

                    text: qsTr("需接入原滑动窗口需量算法")
                }

                NoticeLabel {
                    visible: Boolean(root.v.customBill)

                    warning: true

                    text: qsTr("当前分组使用专属容量")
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
