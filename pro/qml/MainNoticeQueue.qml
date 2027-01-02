import QtQuick

QtObject {
    id: root

    required property var tools

    property var pending: []
    property var current: null

    readonly property bool active: current !== null

    signal displayRequested()

    signal returnPreviewRequested()
    signal closeRequested()

    signal logRequested(string message)
    signal statusRequested(string message)

    // QML 内部信号，用于主窗错误提示条和结构化日志计数。
    // 不要求 Python bridge 新增信号。
    signal errorReported(string title, string message)

    function enqueue(item) {
        const next = pending.slice()

        next.push(item)

        pending = next

        if (current === null)
            advance()
    }

    function advance() {
        if (current !== null || pending.length === 0)
            return

        const next = pending.slice()
        const item = next.shift()

        pending = next
        current = item

        displayRequested()
    }

    function information(title, message) {
        enqueue({
            kind: "information",
            title: String(title || qsTr("提示")),
            message: String(message || "")
        })
    }

    function warning(title, message) {
        enqueue({
            kind: "warning",
            title: String(title || qsTr("提示")),
            message: String(message || "")
        })
    }

    function error(title, message) {
        const errorTitle = String(title || qsTr("错误"))
        const errorMessage = String(message || "")

        errorReported(
            errorTitle,
            errorMessage
        )

        enqueue({
            kind: "error",
            title: errorTitle,
            message: errorMessage
        })
    }

    function question(title, message, callback) {
        enqueue({
            kind: "question",
            title: String(title || qsTr("确认")),
            message: String(message || ""),
            callback: callback
        })
    }

    function generation(message, directory, report, canReturn) {
        enqueue({
            kind: "generation",
            title: qsTr("生成完成"),
            message: String(message || ""),
            directory: directory,
            report: report,
            canReturn: canReturn
        })
    }

    function resolve(action) {
        if (current === null)
            return

        const item = current

        // 先释放当前通知，允许回调过程中安全入队下一条消息。
        current = null

        if (item.kind === "question") {
            if (typeof item.callback === "function")
                item.callback(action === "yes")
        } else if (item.kind === "generation") {
            if (action === "openDirectory") {
                if (item.directory)
                    tools.openDirectory(item.directory)
            } else if (action === "copyDirectory") {
                if (item.directory)
                    tools.copyDirectory(item.directory)
            } else if (action === "openReport") {
                if (item.report)
                    tools.openReport(item.report)
            } else if (action === "returnPreview") {
                if (item.canReturn)
                    returnPreviewRequested()
            }
        }

        Qt.callLater(advance)
    }

    property Connections toolConnections: Connections {
        target: root.tools

        function onInformationRequested(title, message) {
            root.information(
                title,
                message
            )
        }

        function onWarningRequested(title, message) {
            root.warning(
                title,
                message
            )
        }

        function onErrorRequested(title, message) {
            root.error(
                title,
                message
            )
        }

        function onImportConfirmRequested(message) {
            root.question(
                qsTr("确认"),
                message,
                function(accepted) {
                    root.tools.resolveImportConfig(accepted)
                }
            )
        }

        function onRelaunchConfirmRequested(message) {
            root.question(
                qsTr("管理员权限会限制拖放"),
                message,
                function(accepted) {
                    root.tools.resolveRelaunch(accepted)
                }
            )
        }

        function onGenerationDialogRequested(
            message,
            directory,
            report,
            canReturn
        ) {
            root.generation(
                message,
                directory,
                report,
                canReturn
            )
        }

        function onCloseRequested() {
            root.closeRequested()
        }

        function onLogRequested(message) {
            root.logRequested(message)
        }

        function onStatusRequested(message) {
            root.statusRequested(message)
        }
    }
}
