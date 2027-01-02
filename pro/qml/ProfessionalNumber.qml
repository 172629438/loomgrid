import QtQuick
import QtQuick.Controls
import "../../qml_kit"

LgTextField {
    Accessible.name: qsTr("数值输入")
    id: root

    property real value: 0
    property real lower: 0
    property real upper: 1000000000
    property int decimals: 3
    property string suffix: ""

    signal committed(real nextValue)

    implicitWidth: 104
    implicitHeight: 34

    horizontalAlignment: TextInput.AlignRight
    verticalAlignment: TextInput.AlignVCenter

    color: theme.textPrimary
    font.pixelSize: theme.fs2
    selectByMouse: true

    leftPadding: 8
    rightPadding: suffix.length > 0 ? 25 : 8

    validator: DoubleValidator {
        bottom: root.lower
        top: root.upper
        decimals: root.decimals
        notation: DoubleValidator.StandardNotation
        locale: "C"
    }

    background: Rectangle {
        color: theme.bgRaised
        radius: theme.radiusCtl
        border.width: 1
        border.color: root.activeFocus
                      ? theme.accent : theme.lineSubtle
    }

    Text {
        visible: root.suffix.length > 0
        anchors.right: parent.right
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        text: root.suffix
        color: theme.textSecondary
        font.pixelSize: theme.fs2
    }

    function refresh() {
        if (!activeFocus)
            text = Number(value).toFixed(decimals)
    }

    Component.onCompleted: refresh()
    onValueChanged: refresh()
    onDecimalsChanged: refresh()

    onEditingFinished: {
        let number = Number(text)

        if (text.trim().length === 0 || !isFinite(number)) {
            text = Number(value).toFixed(decimals)
            return
        }

        number = Math.max(lower, Math.min(upper, number))
        number = Number(number.toFixed(decimals))

        text = number.toFixed(decimals)

        if (number !== value)
            committed(number)
    }
}
