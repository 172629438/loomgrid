import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../../../qml_kit"

LgTextField {
    Accessible.name: placeholderText.length > 0 ? placeholderText : qsTr("数值输入")
    property var host
    id: numeric

    required property string param

    property real currentValue: 0
    property real lower: 0
    property real upper: 1000000000
    property int decimals: 2
    property string unit: ""

    property bool dirty: false

    implicitWidth: 136
    implicitHeight: theme.inputHeight

    selectByMouse: true

    color: enabled
           ? theme.textPrimary
           : theme.textDisabled

    font.pixelSize: theme.fControl

    horizontalAlignment: TextInput.AlignRight
    verticalAlignment: TextInput.AlignVCenter

    leftPadding: 8
    rightPadding: unit.length > 0
                  ? unitLabel.implicitWidth + 15
                  : 9

    validator: DoubleValidator {
        bottom: numeric.lower
        top: numeric.upper
        decimals: numeric.decimals

        notation: DoubleValidator.StandardNotation
        locale: "C"
    }

    background: Rectangle {
        radius: theme.radiusCtl

        color: numeric.enabled
               ? theme.surfaceInput
               : theme.disabledBg

        border.width: numeric.activeFocus ? 2 : 1

        border.color: numeric.activeFocus
                      ? theme.focus
                      : theme.border
    }

    Caption {
        id: unitLabel

        anchors.right: parent.right
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter

        visible: numeric.unit.length > 0

        text: numeric.unit
        color: theme.textTertiary
    }

    Binding {
        target: numeric
        property: "text"

        when: !numeric.dirty

        value: Number(
            isFinite(numeric.currentValue)
            ? numeric.currentValue
            : 0
        ).toFixed(numeric.decimals)

        restoreMode: Binding.RestoreNone
    }

    function commit() {
        if (!dirty)
            return

        if (acceptableInput && text.trim() !== "") {
            let value = Number(text)

            if (isFinite(value)
                    && value >= lower
                    && value <= upper
                    && value !== currentValue)
                host.setParam(param, value)
        }

        dirty = false
    }

    onTextEdited: dirty = true

    onEditingFinished: commit()

    onActiveFocusChanged: {
        if (!activeFocus)
            commit()
    }

    Keys.onEscapePressed: function(event) {
        dirty = false
        focus = false
        event.accepted = true
    }
}
