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

    function enqueue(item) {
        let next = pending.slice()
        next.push(item)

        pending = next

        if (current === null)
            advance()
    }

    function advance() {
        if (current !== null || pending.length === 0)
            return

        let next = pending.slice()

        current = next.shift()
        pending = next

        displayRequested()
    }

    function information(title, message) {
        enqueue({
            kind: "information",
            title: title,
            message: message
        })
    }

    function warning(title, message) {
        enqueue({
            kind: "warning",
            title: title,
            message: message
        })
    }

    function error(title, message) {
        enqueue({
            kind: "error",
            title: title,
            message: message
        })
    }

    function question(title, message, callback) {
        enqueue({
            kind: "question",
            title: title,
            message: message,
            callback: callback
        })
    }

    function generation(message, directory, report, canReturn) {
        enqueue({
            kind: "generation",
            title: "生成完成",
            message: message,
            directory: directory,
            report: report,
            canReturn: canReturn
        })
    }

    function resolve(action) {
        if (current === null)
            return

        const item = current

        current = null

        if (item.kind === "question") {
            if (typeof item.callback === "function")
                item.callback(action === "yes")
        } else if (item.kind === "generation") {
            if (action === "openDirectory") {
                tools.openDirectory(item.directory)
            } else if (action === "copyDirectory") {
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
            root.information(title, message)
        }

        function onWarningRequested(title, message) {
            root.warning(title, message)
        }

        function onErrorRequested(title, message) {
            root.error(title, message)
        }

        function onImportConfirmRequested(message) {
            root.question(
                "确认",
                message,
                function(accepted) {
                    root.tools.resolveImportConfig(accepted)
                }
            )
        }

        function onRelaunchConfirmRequested(message) {
            root.question(
                "管理员权限会限制拖放",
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
