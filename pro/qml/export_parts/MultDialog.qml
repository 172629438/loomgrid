import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

ConfirmPopup {
    property var host
    property var table: null
    property var messageDialog: null
    id: multDialog

    width: Math.min(410, host.width - 80)

    title: qsTr("批量设置倍率")

    function submit() {
        // 离开 SpinBox，提交用户手工输入的数值。
        multSpin.focus = false

        var value = multSpin.value / 100

        if (host.api.batch(
                "multiplier",
                value.toFixed(2))) {
            close()
            host.scheduleScan()
        }
    }

    contentItem: ColumnLayout {
        spacing: 12

        BodyText {
            host: multDialog.host
            Layout.fillWidth: true

            text: qsTr("输入新的倍率值：")
        }

        CaptionText {
            host: multDialog.host
            Layout.fillWidth: true

            text: qsTr("将修改已选中的 ")
                  + host.api.markedCount
                  + qsTr(" 行，不改变生成勾选。")

            color: host.t.textSecondary
        }

        // SpinBox 使用整数存储，乘以 100 保持批量倍率两位小数。
        LgSpin {
            Accessible.name: qsTr("批量倍率")
            id: multSpin

            Layout.fillWidth: true
            Layout.preferredHeight: host.t.inputHeight

            from: 1
            to: 1000000000

            stepSize: 100

            editable: true

            value: 100

            font.pixelSize: host.t.fControl

            validator: DoubleValidator {
                bottom: 0.01
                top: 10000000.0

                decimals: 2

                notation: DoubleValidator.StandardNotation

                locale: multSpin.locale.name
            }

            textFromValue: function(value, locale) {
                return Number(value / 100).toLocaleString(
                    locale,
                    "f",
                    2
                )
            }

            valueFromText: function(text, locale) {
                var value = Number.fromLocaleString(
                    locale,
                    text
                )

                if (!Number.isFinite(value))
                    return multSpin.value

                return Math.round(value * 100)
            }
        }

        CaptionText {
            host: multDialog.host
            Layout.fillWidth: true

            text: qsTr("范围：0.01 ～ 10000000.00")

            color: host.t.textTertiary
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 6

            spacing: 8

            Item {
                Layout.fillWidth: true
            }

            LgButton {
                text: qsTr("取消")
                variant: "secondary"

                onClicked: multDialog.close()
            }

            LgButton {
                text: qsTr("确定")
                variant: "primary"

                enabled: host.initialized
                         && host.api.markedCount > 0

                onClicked: multDialog.submit()
            }
        }
    }

    onOpened: multSpin.forceActiveFocus()

    onClosed: {
        if (host.initialized && !messageDialog.visible)
            table.forceActiveFocus()
    }
}
