import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs as NativeDialogs
import "../../qml_kit"

MenuBar {
    id: root

    required property var tools

    required property bool editable
    required property bool hasFiles
    required property bool hasSelection
    required property bool canStart

    required property bool darkMode
    // 配色套件：obsidian / jade / copper / steel（默认曜石黄铜）
    property string paletteName: "obsidian"
    required property bool compactMode
    required property bool logExpanded
    // -1 跟随设计系统 / 0 标准 / 1 紧凑（三档菜单的勾选态要靠它）
    required property int densityOverride

    signal addRequested()
    signal addFolderRequested()
    signal removeRequested()
    signal clearRequested()
    signal selectAllRequested()

    signal startRequested()

    signal toggleThemeRequested()
    signal followSystemThemeRequested()
    signal paletteRequested(string key)
    signal toggleLogRequested()
    signal densityRequested(bool compact)
    signal densityFollowRequested()
    signal resetLayoutRequested()

    signal strategyRequested()
    signal strategyStudioRequested()

    signal manualRequested()
    signal shortcutsRequested()

    signal exitRequested()

    implicitHeight: theme.menuBarHeight
    height: implicitHeight

    leftPadding: theme.sp2
    rightPadding: theme.sp2
    topPadding: 0
    bottomPadding: 0

    spacing: theme.sp1

    font.pixelSize: theme.fControl

    background: Rectangle {
        color: theme.surface

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            height: 1
            color: theme.borderSubtle
        }
    }

    delegate: MenuBarItem {
        id: menuEntry

        implicitHeight: root.height

        leftPadding: theme.sp3
        rightPadding: theme.sp3
        topPadding: 0
        bottomPadding: 0

        font.pixelSize: theme.fControl

        background: Rectangle {
            radius: theme.radiusCtl

            color: menuEntry.highlighted
                   ? theme.surfacePressed
                   : menuEntry.hovered
                     ? theme.surfaceHover
                     : theme.transparent
        }
    }

    // ============================================================
    // 文件
    // ============================================================

    LgMenu {
        title: qsTr("文件(&F)")

        Action {
            text: qsTr("添加文件...")
            shortcut: "Ctrl+O"

            enabled: root.editable

            onTriggered: root.addRequested()
        }

        Action {
            text: qsTr("添加文件夹...")

            enabled: root.editable

            onTriggered: root.addFolderRequested()
        }

        MenuSeparator {}

        Action {
            text: qsTr("全选")
            shortcut: "Ctrl+A"

            enabled: root.hasFiles

            onTriggered: root.selectAllRequested()
        }

        Action {
            text: qsTr("移除选中")
            shortcut: "Del"

            enabled: root.editable && root.hasSelection

            onTriggered: root.removeRequested()
        }

        Action {
            text: qsTr("清空列表")

            enabled: root.editable && root.hasFiles

            onTriggered: root.clearRequested()
        }

        MenuSeparator {}

        Action {
            text: qsTr("开始处理")
            shortcut: "Ctrl+Enter"

            enabled: root.canStart

            onTriggered: root.startRequested()
        }

        Action {
            text: qsTr("打开输出目录")

            onTriggered: root.tools.openOutput()
        }

        MenuSeparator {}

        Action {
            text: qsTr("退出")
            shortcut: "Alt+F4"

            onTriggered: root.exitRequested()
        }
    }

    // ============================================================
    // 视图
    // ============================================================

    LgMenu {
        title: qsTr("视图(&V)")

        Action {
            text: qsTr("处理日志")
            shortcut: "Ctrl+L"

            checkable: true
            checked: root.logExpanded

            onTriggered: root.toggleLogRequested()
        }

        MenuSeparator {}

        LgMenu {
            title: qsTr("主题")

            // 2026-12-27：跟随系统已接线——app.followSystemTheme() 读 Windows AppsUseLightTheme（取不到回退浅色）。
            Action {
                text: qsTr("跟随系统")

                onTriggered: root.followSystemThemeRequested()
            }

            MenuSeparator {}

            LgMenuItem {
                text: qsTr("浅色")

                checkable: true
                autoExclusive: true

                checked: !root.darkMode

                onTriggered: {
                    if (root.darkMode)
                        root.toggleThemeRequested()
                }
            }

            LgMenuItem {
                text: qsTr("深色")

                checkable: true
                autoExclusive: true

                checked: root.darkMode

                onTriggered: {
                    if (!root.darkMode)
                        root.toggleThemeRequested()
                }
            }

            MenuSeparator {}

            LgMenu {
                title: qsTr("配色")

                LgMenuItem {
                    text: qsTr("曜石黄铜")
                    checkable: true
                    autoExclusive: true
                    checked: root.paletteName === "obsidian"
                    onTriggered: root.paletteRequested("obsidian")
                }

                LgMenuItem {
                    text: qsTr("墨玉青")
                    checkable: true
                    autoExclusive: true
                    checked: root.paletteName === "jade"
                    onTriggered: root.paletteRequested("jade")
                }

                LgMenuItem {
                    text: qsTr("赤铜岩")
                    checkable: true
                    autoExclusive: true
                    checked: root.paletteName === "copper"
                    onTriggered: root.paletteRequested("copper")
                }

                LgMenuItem {
                    text: qsTr("冷钢蓝")
                    checkable: true
                    autoExclusive: true
                    checked: root.paletteName === "steel"
                    onTriggered: root.paletteRequested("steel")
                }
            }
        }

        LgMenu {
            title: qsTr("界面密度")

            LgMenuItem {
                text: qsTr("跟随设计系统")

                checkable: true
                autoExclusive: true

                checked: root.densityOverride < 0

                onTriggered: root.densityFollowRequested()
            }

            LgMenuItem {
                text: qsTr("标准")

                checkable: true
                autoExclusive: true

                checked: root.densityOverride === 0

                onTriggered: root.densityRequested(false)
            }

            LgMenuItem {
                text: qsTr("紧凑")

                checkable: true
                autoExclusive: true

                checked: root.compactMode

                onTriggered: root.densityRequested(true)
            }
        }

        MenuSeparator {}

        Action {
            text: qsTr("重置窗口布局")

            onTriggered: root.resetLayoutRequested()
        }
    }

    // ============================================================
    // 工具
    // ============================================================

    LgMenu {
        title: qsTr("工具(&T)")

        Action {
            text: qsTr("充放时段策略管理...")

            enabled: root.editable

            onTriggered: root.strategyRequested()
        }

        Action {
            text: qsTr("充放策略生成器...")

            enabled: root.editable

            onTriggered: root.strategyStudioRequested()
        }

        MenuSeparator {}

        Action {
            text: qsTr("导入配置...")

            enabled: root.editable

            onTriggered: importDialog.open()
        }

        Action {
            text: qsTr("导出配置...")

            onTriggered: exportDialog.open()
        }
    }

    // ============================================================
    // 帮助
    // ============================================================

    LgMenu {
        title: qsTr("帮助(&H)")

        Action {
            text: qsTr("使用手册")
            shortcut: "F1"

            onTriggered: root.manualRequested()
        }

        Action {
            text: qsTr("快捷键说明")

            onTriggered: root.shortcutsRequested()
        }

        MenuSeparator {}

        Action {
            text: qsTr("关于 LoomGrid Pro")

            onTriggered: root.tools.showAbout()
        }
    }

    // ============================================================
    // 兼容快捷键
    //
    // Enter 与 Return 在 Qt 中可能对应不同的键值。
    // 菜单承担 Ctrl+Enter，额外兼容主键盘 Ctrl+Return。
    // ============================================================

    Shortcut {
        sequences: ["Ctrl+Return", "F5"]

        context: Qt.WindowShortcut

        enabled: root.canStart

        onActivated: root.startRequested()
    }

    Shortcut {
        sequence: "Ctrl+T"

        context: Qt.WindowShortcut

        onActivated: root.toggleThemeRequested()
    }

    Shortcut {
        sequence: "Ctrl+Q"

        context: Qt.WindowShortcut

        onActivated: root.exitRequested()
    }

    // ============================================================
    // 原有配置导入 / 导出
    // ============================================================

    NativeDialogs.FileDialog {
        id: importDialog

        title: qsTr("导入配置")

        fileMode: NativeDialogs.FileDialog.OpenFile

        nameFilters: [
            qsTr("JSON 配置文件 (*.json)")
        ]

        onAccepted: {
            if (root.editable)
                root.tools.requestImportConfig(selectedFile)
        }
    }

    NativeDialogs.FileDialog {
        id: exportDialog

        title: qsTr("导出配置")

        fileMode: NativeDialogs.FileDialog.SaveFile

        defaultSuffix: "json"

        nameFilters: [
            qsTr("JSON 配置文件 (*.json)")
        ]

        onAccepted: {
            root.tools.exportConfig(selectedFile)
        }
    }
}
