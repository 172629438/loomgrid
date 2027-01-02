pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs
import "../../qml_kit"
import "export_confirm_parts"

RunPanelWindow {
    id: root

    title: qsTr("生成确认清单")

    minimumWidth: 900
    minimumHeight: 560
    defaultWidth: 1100
    defaultHeight: 700

    readonly property var stats: api.stats

    // 表格几何。表头、数据行和浮动编辑器共用同一套列坐标。
    readonly property int rowHeight: 32
    readonly property int editorHeight: 28
    readonly property int headerHeight: 36
    readonly property int controlHeight: 32

    readonly property int checkWidth: 60
    readonly property int assetWidth: 145
    readonly property int monthWidth: 104
    readonly property int multWidth: 120
    readonly property int billWidth: 120
    readonly property int highlightWidth: 62

    readonly property int multX:
        checkWidth + assetWidth + monthWidth

    readonly property int billX:
        multX + multWidth

    readonly property int fixedColumnsWidth:
        billX + billWidth + highlightWidth

    readonly property int checkedCount:
        Number(stats.checked || 0)

    readonly property int overwriteCount:
        Number(stats.overwrite || 0)

    readonly property int customMultCount:
        Number(stats.customMult || 0)

    readonly property int customBillCount:
        Number(stats.customBill || 0)

    readonly property bool hasOverwrite:
        checkedCount > 0 && overwriteCount > 0

    readonly property bool hasCustom:
        customMultCount > 0 || customBillCount > 0

    readonly property string customSummary: {
        let parts = []

        if (customMultCount > 0)
            parts.push(qsTr("自定义倍率 ") + customMultCount + qsTr(" 项"))

        if (customBillCount > 0)
            parts.push(qsTr("自定义容量 ") + customBillCount + qsTr(" 项"))

        return parts.join(" · ")
    }

    property string editMode: ""
    property bool noticePending: false

    function requireMarked() {
        if (api.markedCount > 0)
            return true

        inform(qsTr("提示"), qsTr("请先选中要修改的行"))
        return false
    }

    function beginBatch(mode) {
        exportPage.finishEdit(true, false)

        if (noticePending || !requireMarked())
            return

        editMode = mode

        batchInput.text = mode === "mult"
                        ? Number(api.globalMultiplier).toFixed(2)
                        : ""

        batchDialog.open()
    }

    function beginReset() {
        exportPage.finishEdit(true, false)

        if (noticePending || !requireMarked())
            return

        resetDialog.open()
    }

    function beginBrowse() {
        exportPage.finishEdit(true, false)

        if (noticePending)
            return

        folderPicker.currentFolder = api.folderUrl()
        folderPicker.open()
    }

    function beginNewFolder() {
        exportPage.finishEdit(true, false)

        if (noticePending)
            return

        folderName.text = qsTr("子目录")
        folderDialog.open()
    }

    function confirmExport() {
        exportPage.finishEdit(true, false)

        if (noticePending || checkedCount <= 0)
            return

        api.confirm()
    }

    function backToPreview() {
        exportPage.finishEdit(true, false)

        if (!noticePending)
            api.returnPreview()
    }

    onStarting: {
        editMode = ""
        noticePending = false
        exportPage.start()
    }

    onStopping: {
        exportPage.stop()

        batchDialog.close()
        resetDialog.close()
        folderDialog.close()
        folderPicker.close()

        noticePending = false
    }

    onNoticeAcknowledged: {
        noticePending = false
    }

    Connections {
        target: root.api

        function onChanged() {
            exportPage.syncDirectory(false)
        }

        // 提示框的显示仍由 RunPanelWindow 负责。
        // 编辑提交触发后端校验提示时，不继续执行后续生成或跳格。
        function onNotice(title, message) {
            root.noticePending = true
        }
    }

    // ------------------------------------------------------------------
    // 页面基础控件
    // ------------------------------------------------------------------





    // ------------------------------------------------------------------
    // ExportConfirmPage
    //
    // 当前文件内定义完整页面，保持 RunPanelWindow 的生命周期与 api 契约。
    // 表格只有一个浮动 TextField，普通单元格不实例化输入框。
    // ------------------------------------------------------------------


    // ------------------------------------------------------------------
    // 页面实例
    // ------------------------------------------------------------------

    ExportConfirmPage {
        host: root
        id: exportPage

        anchors.fill: parent

        anchors.leftMargin: 20
        anchors.rightMargin: 20
        anchors.topMargin: 16
        anchors.bottomMargin: 16
    }

    // ------------------------------------------------------------------
    // 原生目录选择
    // ------------------------------------------------------------------

    NativeDialogs.FolderDialog {
        id: folderPicker

        title: qsTr("选择目录")

        onAccepted: {
            root.api.chooseFolder(selectedFolder)
            exportPage.syncDirectory(true)
        }
    }

    // ------------------------------------------------------------------
    // 批量设置倍率 / 容量
    // ------------------------------------------------------------------

    Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        id: batchDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true

        width: 390

        title: root.editMode === "mult"
               ? qsTr("批量设置倍率")
               : qsTr("批量设置容量")

        closePolicy: Popup.CloseOnEscape

        function submit() {
            const ok = root.editMode === "mult"
                       ? root.api.batchMultiplier(batchInput.text)
                       : root.api.batchBilling(batchInput.text)

            if (ok)
                close()
        }

        onOpened: {
            batchInput.forceActiveFocus()
            batchInput.selectAll()
        }

        contentItem: ColumnLayout {
            spacing: 12

            Label {
                Layout.fillWidth: true

                text: qsTr("已选中 ") + root.api.markedCount + qsTr(" 行")

                color: root.muted
                font.pixelSize: root.smallSize
            }

            Label {
                Layout.fillWidth: true

                color: root.ink
                wrapMode: Text.Wrap

                text: root.editMode === "mult"
                      ? qsTr("输入新的倍率值（0.01 ～ 10000000）:")
                      : qsTr("输入容量值（留空表示删除容量）:")
            }

            LgTextField {
                Accessible.name: qsTr("容量或倍率输入")
                id: batchInput

                Layout.fillWidth: true
                Layout.preferredHeight: root.controlHeight

                selectByMouse: true

                color: root.ink

                inputMethodHints: Qt.ImhFormattedNumbersOnly

                onAccepted: batchDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                ActionButton {
                    host: root
                    text: qsTr("取消")

                    onClicked: batchDialog.close()
                }

                ActionButton {
                    host: root
                    text: qsTr("确定")

                    highlighted: true

                    onClicked: batchDialog.submit()
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 重置自定义确认
    // ------------------------------------------------------------------

    Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        id: resetDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: qsTr("确认")

        modal: true

        width: 400

        closePolicy: Popup.CloseOnEscape

        standardButtons: Dialog.Yes | Dialog.No

        contentItem: Label {
            padding: 10

            color: root.ink
            wrapMode: Text.Wrap
            textFormat: Text.PlainText

            text: qsTr("清除选中行的所有自定义倍率和容量？")
        }

        onAccepted: root.api.resetCustom()
    }

    // ------------------------------------------------------------------
    // 新建文件夹
    // ------------------------------------------------------------------

    Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        id: folderDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: qsTr("新建文件夹")

        modal: true

        width: 390

        closePolicy: Popup.CloseOnEscape

        function submit() {
            if (root.api.makeFolder(folderName.text)) {
                exportPage.syncDirectory(true)
                close()
            }
        }

        onOpened: {
            folderName.forceActiveFocus()
            folderName.selectAll()
        }

        contentItem: ColumnLayout {
            spacing: 12

            Label {
                Layout.fillWidth: true

                text: qsTr("输入文件夹名称:")
                color: root.ink
            }

            LgTextField {
                Accessible.name: qsTr("文件夹名称")
                id: folderName

                Layout.fillWidth: true
                Layout.preferredHeight: root.controlHeight

                selectByMouse: true

                color: root.ink

                onAccepted: folderDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                ActionButton {
                    host: root
                    text: qsTr("取消")

                    onClicked: folderDialog.close()
                }

                ActionButton {
                    host: root
                    text: qsTr("确定")

                    highlighted: true

                    onClicked: folderDialog.submit()
                }
            }
        }
    }
}
