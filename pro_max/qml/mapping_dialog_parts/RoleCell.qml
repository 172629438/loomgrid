import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Item {
    property var host
    property var fieldsTableRef: null
id: roleCell

required property string field
required property string labelText
required property string columnName
required property bool headerCell

property bool available: true

readonly property bool loadCell: field === "load"
readonly property bool multiple: loadCell && host.multiLoad

readonly property bool selected: {
    if (headerCell || columnName.length === 0)
        return false

    if (loadCell)
        return host.isLoadColumn(columnName)

    return host.v[field] === columnName
}

readonly property bool invalid:
    !!host.fieldErrors[field]

Layout.preferredWidth: Math.max(
    62,
    Math.min(94, Math.floor(fieldsTableRef.width * 0.14))
)

Layout.minimumWidth: 62
Layout.fillHeight: true

Label {
    anchors.fill: parent

    visible: roleCell.headerCell

    text: roleCell.labelText

    color: roleCell.invalid
           ? host.danger
           : roleCell.available ? host.ink : host.muted

    font.pixelSize: host.smallSize
    font.bold: true

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
    textFormat: Text.PlainText
    elide: Text.ElideRight
}

LgRadio {
    id: singleRole

    anchors.centerIn: parent

    visible: !roleCell.headerCell && !roleCell.multiple
    enabled: roleCell.available && !host.busy

    implicitWidth: 32
    implicitHeight: 32

    padding: 0

    checked: roleCell.selected

    Accessible.name: roleCell.labelText + "："
                     + roleCell.columnName

    onClicked: {
        if (!roleCell.selected) {
            host.api.setField(
                roleCell.field,
                roleCell.columnName
            )
        }
    }

    ToolTip.visible: hovered
    ToolTip.delay: 450

    ToolTip.text: roleCell.selected
                  ? qsTr("当前") + roleCell.labelText
                    + "：" + roleCell.columnName
                  : qsTr("将“") + roleCell.columnName
                    + qsTr("”设为") + roleCell.labelText
}

LgCheck {
    id: multipleRole

    anchors.centerIn: parent

    visible: !roleCell.headerCell && roleCell.multiple
    enabled: roleCell.available && !host.busy

    implicitWidth: 32
    implicitHeight: 32

    padding: 0

    checked: roleCell.selected

    Accessible.name: roleCell.labelText + "："
                     + roleCell.columnName

    onClicked: {
        host.api.toggleLoad(
            roleCell.columnName,
            checked
        )
    }

    ToolTip.visible: hovered
    ToolTip.delay: 450

    ToolTip.text: roleCell.selected
                  ? qsTr("取消选择“") + roleCell.columnName + "”"
                  : qsTr("选择“") + roleCell.columnName
                    + qsTr("”作为") + roleCell.labelText
}
    }
