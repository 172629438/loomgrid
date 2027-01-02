import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

ColumnLayout {
    property var host
    property var hostAlias: host
id: fieldRow

required property string labelText
required property string field
required property string selectedValue

property bool optional: false
property bool available: true
property string helpText: ""

readonly property var options:
    optional ? host.optionalColumnNames : host.columnNames

readonly property bool invalid:
    !!host.fieldErrors[field]

readonly property string sampleText:
    host.fieldPreview(field)

Layout.fillWidth: true
spacing: 3

RowLayout {
    Layout.fillWidth: true
    spacing: 8

    Label {
        Layout.preferredWidth: 94
        Layout.minimumWidth: 94

        text: fieldRow.labelText
        color: fieldRow.invalid ? host.danger : host.ink
        textFormat: Text.PlainText

        font.pixelSize: host.bodySize
    }

    FieldCombo {
        host: hostAlias
        enabled: fieldRow.available && !host.busy

        model: fieldRow.options
        invalid: fieldRow.invalid

        currentIndex: host.indexOfValue(
            fieldRow.options,
            fieldRow.selectedValue
        )

        hintText: {
            const parts = []

            if (fieldRow.helpText.length > 0)
                parts.push(fieldRow.helpText)

            if (fieldRow.selectedValue.length > 0)
                parts.push(qsTr("当前列：") + fieldRow.selectedValue)

            if (fieldRow.sampleText.length > 0)
                parts.push(qsTr("样例：") + fieldRow.sampleText)

            return parts.join("\n")
        }

        onActivated: function(index) {
            if (index >= 0 && index < fieldRow.options.length) {
                host.api.setField(
                    fieldRow.field,
                    fieldRow.options[index]
                )
            }
        }
    }
}

HintLabel {
    host: hostAlias
    visible: fieldRow.invalid

    Layout.leftMargin: 102

    color: host.danger
    text: host.fieldErrorText(fieldRow.field)
}
    }
