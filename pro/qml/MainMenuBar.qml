import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs as NativeDialogs

MenuBar {
    id: root

    required property var tools

    required property bool editable
    required property bool hasFiles
    required property bool canStart
    required property bool darkMode

    signal addRequested()
    signal clearRequested()
    signal startRequested()
    signal toggleThemeRequested()
    signal exitRequested()

    Menu {
        title: "文件"

        Action {
            text: "添加表格文件..."
            shortcut: "Ctrl+O"
            enabled: root.editable

            onTriggered: root.addRequested()
        }

        Action {
            text: "清空文件列表"
            enabled: root.editable && root.hasFiles

            onTriggered: root.clearRequested()
        }

        MenuSeparator {}

        Action {
            text: "开始处理"
            enabled: root.canStart

            onTriggered: root.startRequested()
        }

        MenuSeparator {}

        Action {
            text: "打开输出文件夹"

            onTriggered: root.tools.openOutput()
        }

        MenuSeparator {}

        Action {
            text: "导入配置..."
            enabled: root.editable

            onTriggered: importDialog.open()
        }

        Action {
            text: "导出配置..."

            onTriggered: exportDialog.open()
        }

        MenuSeparator {}

        Action {
            text: "退出"
            shortcut: "Ctrl+Q"

            onTriggered: root.exitRequested()
        }
    }

    Menu {
        title: "视图"

        Action {
            text: "深色模式"
            shortcut: "Ctrl+T"

            checkable: true
            checked: root.darkMode

            onTriggered: root.toggleThemeRequested()
        }
    }

    Menu {
        title: "帮助"

        Action {
            text: "关于"

            onTriggered: root.tools.showAbout()
        }
    }

    Shortcut {
        sequence: "F5"
        context: Qt.ApplicationShortcut

        enabled: root.canStart

        onActivated: root.startRequested()
    }

    NativeDialogs.FileDialog {
        id: importDialog

        title: "导入配置"
        fileMode: NativeDialogs.FileDialog.OpenFile

        nameFilters: [
            "JSON配置文件 (*.json)"
        ]

        onAccepted: {
            root.tools.requestImportConfig(selectedFile)
        }
    }

    NativeDialogs.FileDialog {
        id: exportDialog

        title: "导出配置"
        fileMode: NativeDialogs.FileDialog.SaveFile

        defaultSuffix: "json"

        nameFilters: [
            "JSON配置文件 (*.json)"
        ]

        onAccepted: {
            root.tools.exportConfig(selectedFile)
        }
    }
}
