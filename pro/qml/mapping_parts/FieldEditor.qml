import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"
import ".."

RowLayout {
    property var host: null
    id: fieldEditor

    property string caption: ""
    property string fieldKey: ""
    property bool optional: false
    property string tip: ""

    readonly property string selectedValue:
        host.plainValue(host.form[fieldKey])

    readonly property bool recommended:
        host.marked(fieldKey, selectedValue)

    Layout.fillWidth: true
    Layout.minimumWidth: 0

    spacing: 10

    function focusEditor() {
        editor.forceActiveFocus()

        if (editor.enabled && editor.count > 0)
            editor.popup.open()
    }

    BodyText {
        host: host
        Layout.preferredWidth: 55
        Layout.maximumWidth: 55

        text: fieldEditor.caption

        color: fieldEditor.enabled
               ? theme.textSecondary
               : theme.textDisabled
    }

    ChoiceBox {
        host: host
        id: editor

        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 160
        Layout.preferredHeight: theme.inputHeight

        model: fieldEditor.optional
               ? (host ? host.optionalCols : [])
               : (host ? host.cols : [])

        currentIndex: {
            if (!host)
                return fieldEditor.optional ? 0 : -1

            var index = host.cols.indexOf(
                fieldEditor.selectedValue
            )

            if (fieldEditor.optional)
                return index < 0 ? 0 : index + 1

            return index
        }

        displayText: {
            if (!fieldEditor.enabled
                    && fieldEditor.fieldKey === "time_col") {
                return qsTr("不使用")
            }

            if (currentIndex < 0)
                return fieldEditor.optional ? qsTr("不使用") : qsTr("请选择")

            if (fieldEditor.optional && currentIndex === 0)
                return qsTr("不使用")

            return currentText
        }

        onActivated: function(index) {
            if (fieldEditor.optional) {
                host.api.setField(
                    fieldEditor.fieldKey,
                    index === 0
                    ? ""
                    : host.cols[index - 1]
                )
            } else if (index >= 0 && index < host.cols.length) {
                host.api.setField(
                    fieldEditor.fieldKey,
                    host.cols[index]
                )
            }
        }

        ToolTip.visible: hovered
                         && (fieldEditor.tip.length > 0
                             || fieldEditor.recommended
                             || fieldEditor.selectedValue.length > 0)

        ToolTip.delay: 550

        ToolTip.text: {
            var lines = []

            if (fieldEditor.selectedValue.length > 0
                    && fieldEditor.enabled) {
                lines.push(fieldEditor.selectedValue)
            }

            if (fieldEditor.recommended && fieldEditor.enabled)
                lines.push(qsTr("自动识别"))

            if (fieldEditor.tip.length > 0)
                lines.push(fieldEditor.tip)

            return lines.join("\n")
        }
    }
}
