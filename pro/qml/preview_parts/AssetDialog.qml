import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

Dialog {
    property var host
    id: assetDialog
    enter: LgPopupIn {}
    exit: LgPopupOut {}

    property var chosen: ({})

    anchors.centerIn: parent

    title: qsTr("按表号多选")

    modal: true

    width: 420
    height: Math.min(540, host.height - 80)

    padding: 16

    standardButtons: Dialog.Ok | Dialog.Cancel

    contentItem: ColumnLayout {
        spacing: 8

        BodyLabel {
            host: assetDialog.host
            text: qsTr("勾选表号:")
        }

        Rule { host: assetDialog.host }

        ListView {
            id: assetList

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            clip: true

            model: host.v.assets || []

            boundsBehavior: Flickable.StopAtBounds

            ScrollBar.vertical: ScrollBar {}

            delegate: Check {
                host: assetDialog.host
                required property int index
                required property string modelData

                width: assetList.width - 12

                text: modelData

                checked: !!assetDialog.chosen[index]

                onClicked: {
                    const next = Object.assign(
                        {}, assetDialog.chosen
                    )

                    next[index] = checked
                    assetDialog.chosen = next
                }
            }
        }
    }

    onAccepted: {
        const selected = []
        const assets = host.v.assets || []

        for (let i = 0; i < assets.length; ++i) {
            if (chosen[i])
                selected.push(assets[i])
        }

        host.run("assets", {assets: selected})
    }
}
