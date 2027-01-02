import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

Control {
    id: control

    property real value: 0
    property real minimum: 0
    property real maximum: 10000000
    property real step: 1
    property int decimals: 2
    property bool readOnly: false
    property bool customValue: false
    property string hint: ""

    signal committed(real newValue)

    implicitWidth: 160
    implicitHeight: 34

    function normalized(v) {
        const n = Number(v)

        if (!isFinite(n))
            return control.value

        return Number(
            Math.max(
                control.minimum,
                Math.min(control.maximum, n)
            ).toFixed(control.decimals)
        )
    }

    function refresh() {
        field.text = Number(control.value).toFixed(control.decimals)
    }

    function commit() {
        if (control.readOnly) {
            refresh()
            return
        }

        const raw = field.text.trim()

        if (raw.length === 0 || !isFinite(Number(raw))) {
            refresh()
            return
        }

        const n = normalized(raw)
        field.text = n.toFixed(control.decimals)

        if (n !== control.value)
            control.committed(n)
    }

    function adjust(direction) {
        if (control.readOnly)
            return

        const base = field.text.trim().length
            ? Number(field.text)
            : control.value

        const n = normalized(base + direction * control.step)

        field.text = n.toFixed(control.decimals)
        control.committed(n)
    }

    // 正在输入时不被外部值变化（refresh）覆盖（walkthrough #53）：
    // 失焦时 onActiveFocusChanged → commit() 会把输入提交/规范化
    onValueChanged: {
        if (!field.activeFocus)
            refresh()
    }
    onDecimalsChanged: refresh()
    onReadOnlyChanged: refresh()

    Component.onCompleted: refresh()

    background: Rectangle {
        radius: theme.radiusCtl
        color: control.customValue
            ? "#FFF2B8"
            : control.readOnly
              ? theme.bgPanel
              : theme.bgRaised

        border.color: field.activeFocus
            ? theme.accent
            : theme.lineSubtle

        border.width: 1
    }

    contentItem: RowLayout {
        spacing: 0

        LgTextField {
            Accessible.name: control.hint.length > 0 ? control.hint : qsTr("数值输入")
            id: field

            Layout.fillWidth: true
            Layout.fillHeight: true

            background: Item {}

            readOnly: control.readOnly
            selectByMouse: true

            horizontalAlignment: TextInput.AlignRight

            color: control.customValue
                ? "#202020"
                : control.readOnly
                  ? theme.textTertiary
                  : theme.textPrimary

            leftPadding: 6
            rightPadding: 6

            validator: DoubleValidator {
                bottom: control.minimum
                top: control.maximum
                decimals: control.decimals
                notation: DoubleValidator.StandardNotation
                locale: "C"
            }

            onEditingFinished: control.commit()

            onActiveFocusChanged: {
                if (!activeFocus)
                    control.commit()
            }

            Keys.onUpPressed: function(event) {
                control.adjust(1)
                event.accepted = true
            }

            Keys.onDownPressed: function(event) {
                control.adjust(-1)
                event.accepted = true
            }

            ToolTip.visible: hovered && control.hint.length > 0
            ToolTip.text: control.hint
        }

        ColumnLayout {
            spacing: 0

            Layout.preferredWidth: 25
            Layout.fillHeight: true

            ToolButton {
                Accessible.name: String(text || "").replace(/&/g, "")
                Layout.fillWidth: true
                Layout.fillHeight: true

                implicitHeight: 16

                enabled: !control.readOnly
                text: "＋"
                padding: 0
                autoRepeat: true

                onClicked: control.adjust(1)
            }

            ToolButton {
                Accessible.name: String(text || "").replace(/&/g, "")
                Layout.fillWidth: true
                Layout.fillHeight: true

                implicitHeight: 16

                enabled: !control.readOnly
                text: "－"
                padding: 0
                autoRepeat: true

                onClicked: control.adjust(-1)
            }
        }
    }
}
