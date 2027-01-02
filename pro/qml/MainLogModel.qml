import QtQuick

ListModel {
    id: root

    property int maximumBlockCount: 2000

    // 统计当前保留日志中的结构化错误消息数量。
    // 多行错误只计一次，不通过普通日志中的自然语言猜测错误。
    property int errorCount: 0

    signal appended()

    function timestamp() {
        return Qt.formatTime(
            new Date(),
            "HH:mm:ss"
        )
    }

    function appendMessage(message) {
        appendTimestampedMessage(
            "[" + timestamp() + "] " + String(message),
            false
        )
    }

    function appendError(message) {
        appendTimestampedMessage(
            "[" + timestamp() + qsTr("] [错误] ") + String(message),
            true
        )
    }

    function appendTimestampedMessage(message, isError) {
        const lines = String(message)
            .replace(/\r\n/g, "\n")
            .replace(/\r/g, "\n")
            .split("\n")

        const errorMessage = isError === true

        for (let index = 0; index < lines.length; ++index) {
            append({
                line: lines[index],
                errorLine: errorMessage,
                errorStart: errorMessage && index === 0
            })
        }

        if (errorMessage)
            ++errorCount

        const limit = Math.max(1, maximumBlockCount)
        const excess = count - limit

        if (excess > 0) {
            let removedErrors = 0

            for (let index = 0; index < excess; ++index) {
                if (get(index).errorStart)
                    ++removedErrors
            }

            remove(0, excess)

            errorCount = Math.max(
                0,
                errorCount - removedErrors
            )
        }

        appended()
    }

    function clearMessages() {
        clear()

        errorCount = 0
    }
}
